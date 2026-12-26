"""The AI client: what happens when a model is busy, slow, out of quota or refuses a setting."""
import unittest
from unittest import mock

from learnexpress import config, llm


def reply(status=200, content='{"ok": true}', text="busy"):
    response = mock.Mock(status_code=status, text="" if status == 200 else text)
    response.json.return_value = {"choices": [{"message": {"content": content}}]}
    return response


class ClientTest(unittest.TestCase):
    def setUp(self):
        settings = {"LLM_MODEL": "main-model", "LLM_FALLBACK_MODEL": "backup-model", "LLM_API_KEY": "test-key",
                    "LLM_TIMEOUT_SECONDS": 25.0}
        for patcher in [mock.patch.object(config, name, value) for name, value in settings.items()] + [
                mock.patch.object(llm.time, "sleep")]:
            patcher.start()
            self.addCleanup(patcher.stop)
        for state in (llm._thinking, llm._cooldown):
            state.clear()
            self.addCleanup(state.clear)

    def ask(self, replies, times=1):
        """Asks the model and returns the models that were called."""
        with mock.patch.object(llm.requests, "post", side_effect=replies) as post:
            for _ in range(times):
                self.assertEqual(llm.chat_json("system", "user"), {"ok": True})
        self.calls = [call.kwargs for call in post.call_args_list]
        return [call["json"]["model"] for call in self.calls]


class BusyTests(ClientTest):
    def test_busy_main_model_hands_over_to_the_backup(self):
        self.assertEqual(self.ask([reply(503), reply()]), ["main-model", "backup-model"])

    def test_a_slow_model_counts_as_busy(self):
        self.assertEqual(self.ask([llm.requests.Timeout(), reply()]), ["main-model", "backup-model"])
        self.assertEqual(self.calls[0]["timeout"], llm.ATTEMPT_SECONDS)

    def test_a_broken_backup_gives_the_main_model_one_more_try(self):
        self.assertEqual(self.ask([reply(503), reply(404), reply()]), ["main-model", "backup-model", "main-model"])

    def test_a_model_that_does_not_exist_hands_over(self):
        self.assertEqual(self.ask([reply(404, text="model not found"), reply()]), ["main-model", "backup-model"])

    def test_a_bad_key_is_not_retried(self):
        bad = reply(400, text='{"error": {"message": "API key not valid. Please pass a valid API key."}}')
        with mock.patch.object(llm.requests, "post", return_value=bad) as post:
            with self.assertRaises(llm.KeyProblem):
                llm.chat_json("system", "user")
        self.assertEqual(post.call_count, 1)

    def test_a_refused_thinking_level_steps_up_and_is_remembered(self):
        refused = reply(400, text='[{"error": {"code": 400, "message": "Thinking level MINIMAL is not supported for '
                                  'this model. Please retry with other thinking level."}}]')
        self.assertEqual(self.ask([refused, reply(), reply()], times=2), ["main-model"] * 3)
        self.assertEqual([c["json"].get("reasoning_effort") for c in self.calls], ["minimal", "low", "low"])

    def test_a_model_without_quota_rests(self):
        daily = reply(429, text='[{"error": {"code": 429, "message": "You exceeded your current quota", "details": '
                                '[{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}}]')
        # The second question does not waste a call on the resting model.
        self.assertEqual(self.ask([daily, reply(), reply()], times=2), ["main-model", "backup-model", "backup-model"])

    def test_the_error_names_every_model_that_failed(self):
        limited = reply(429, text='{"error": {"message": "Please retry in 20s."}}')
        with mock.patch.object(llm.requests, "post", return_value=limited), self.assertRaises(llm.LLMError) as caught:
            llm.chat_json("system", "user")
        self.assertIn("main-model: rate limit, retry in 20s", str(caught.exception))
        self.assertIn("backup-model: rate limit, retry in 20s", str(caught.exception))

    def test_gives_up_when_everything_is_busy(self):
        with mock.patch.object(llm.requests, "post", return_value=reply(503)) as post, self.assertRaises(llm.LLMError):
            llm.chat_json("system", "user")
        self.assertEqual(post.call_count, 3)

    def test_gemini_keeps_its_default_temperature(self):
        with mock.patch.object(config, "LLM_BASE_URL", "https://generativelanguage.googleapis.com/v1beta/openai/"):
            self.ask([reply()])
        self.assertNotIn("temperature", self.calls[0]["json"])  # Google: below 1.0 can cause looping


class TranscribeTests(ClientTest):
    def transcribe(self):
        with mock.patch.object(llm.requests, "post", return_value=reply(content="u of t is zero")) as post:
            self.assertEqual(llm.transcribe("UklGRg==", "en-IN"), "u of t is zero")
        return post.call_args.kwargs

    def test_the_light_models_go_first(self):
        with mock.patch.object(config, "LLM_TRANSCRIBE_MODEL", "light-model, light-two"):
            self.assertEqual(self.transcribe()["json"]["model"], "light-model")
            self.assertEqual(llm._ladder(config.LLM_TRANSCRIBE_MODEL), ["light-model", "light-two", "main-model", "backup-model"])

    def test_audio_travels_as_wav(self):
        audio = self.transcribe()["json"]["messages"][0]["content"][1]
        self.assertEqual((audio["type"], audio["input_audio"]["format"]), ("input_audio", "wav"))

    def test_a_long_recording_gets_more_time(self):
        with mock.patch.object(config, "LLM_TIMEOUT_SECONDS", 40.0):
            self.assertEqual(self.transcribe()["timeout"], llm.TRANSCRIBE_ATTEMPT_SECONDS)


class JsonTests(unittest.TestCase):
    def test_reads_json_inside_code_fences(self):
        self.assertEqual(llm.parse_json_block('Sure!\n```json\n{"a": [1]}\n```'), {"a": [1]})

    def test_rejects_replies_without_json(self):
        for text in ("I cannot help with that.", "", None, "[1, 2]", "{broken"):
            with self.subTest(text), self.assertRaises(llm.LLMError):
                llm.parse_json_block(text)


if __name__ == "__main__":
    unittest.main()
