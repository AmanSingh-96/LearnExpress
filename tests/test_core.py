"""Core tests. Run from the project folder:  python -m unittest -v

They use only the standard library, a temporary data folder and no network.
"""
import json
import os
import tempfile
import unittest
from unittest import mock

# Settings are read at import time, so set them before importing the app.
_DATA = tempfile.mkdtemp(prefix="learnexpress-test-")
os.environ["DATA_DIR"] = _DATA
os.environ.pop("LLM_API_KEY", None)

from learnexpress import config, evaluator, keyword_check, llm, seed_data  # noqa: E402
import app as webapp  # noqa: E402

UNIT_STEP = seed_data.SEED_ASSIGNMENTS[0]["questions"][0]


class KeywordCheckTests(unittest.TestCase):
    def test_full_english_answer_covers_every_idea(self):
        answer = ("u of t is zero when t is less than zero and one when t is greater than zero. "
                  "At zero it jumps suddenly from zero to one. We use it to represent a switch turning on.")
        covered, missing = keyword_check.check(UNIT_STEP["keyPoints"], answer)
        self.assertEqual(covered, [0, 1, 2, 3])
        self.assertEqual(missing, [])

    def test_vague_answer_covers_nothing(self):
        answer = "Unit step function is a very important function in signals and systems, it is a step."
        covered, _ = keyword_check.check(UNIT_STEP["keyPoints"], answer)
        self.assertEqual(covered, [])

    def test_hindi_answer_is_understood(self):
        answer = "जब t शून्य से कम होता है तो u(t) शून्य होता है, और t शून्य से ज्यादा होने पर एक।"
        covered, _ = keyword_check.check(UNIT_STEP["keyPoints"], answer)
        self.assertIn(0, covered)
        self.assertIn(1, covered)

    def test_number_words_and_digits_match(self):
        self.assertEqual(keyword_check.tokenize("zero one"), keyword_check.tokenize("0 1"))

    def test_title_is_kept_out_of_matching(self):
        title, phrases = keyword_check.parse_key_point("Forward bias :: current flows / conducts")
        self.assertEqual(title, "Forward bias")
        self.assertEqual(phrases, ["current flows", "conducts"])

    def test_recovered_ideas_earn_half_marks(self):
        self.assertEqual(keyword_check.score(4, 4), 10.0)
        self.assertEqual(keyword_check.score(3, 4, recovered_count=1), 8.8)  # 8.75 rounds up
        self.assertEqual(keyword_check.score(0, 4, recovered_count=1), 1.3)
        self.assertEqual(keyword_check.score(0, 0), 0.0)


class EvaluatorDemoTests(unittest.TestCase):
    def test_followup_asks_about_the_first_missing_idea(self):
        answer = "u(t) is zero when t is negative and one when t is positive."
        result = evaluator.make_followup(UNIT_STEP, answer, "en-IN", force_demo=True)
        self.assertIn("What happens at t = 0", result["followUp"])
        self.assertEqual(result["mode"], "demo")

    def test_followup_in_hindi(self):
        result = evaluator.make_followup(UNIT_STEP, "पता नहीं", "hi-IN", force_demo=True)
        self.assertRegex(result["followUp"], "[ऀ-ॿ]")

    def test_idea_fixed_in_followup_is_marked_and_half_counted(self):
        answer = ("u of t is zero when t is less than zero and one when t is greater than zero. "
                  "We use it to represent a switch turning on.")
        result = evaluator.evaluate(UNIT_STEP, answer, "What happens at t = 0?",
                                    "It jumps suddenly from zero to one at zero.", "en-IN", force_demo=True)
        self.assertEqual(result["recoveredIdx"], [2])
        self.assertEqual(result["missingIdx"], [])
        self.assertEqual(result["score"], 8.8)
        self.assertEqual(result["clarity"], "clear")

    def test_short_answer_and_skipped_followup_are_flagged(self):
        result = evaluator.evaluate(UNIT_STEP, "It is a step.", "Why?", "", "en-IN", force_demo=True)
        self.assertIn("Very short answer", result["flags"])
        self.assertIn("Follow-up not answered", result["flags"])

    def test_class_insights_find_the_most_missed_idea(self):
        submissions = [
            {"aiScore": 10.0, "answers": [{"questionIndex": 0, "result": {"missingIdx": []}}]},
            {"aiScore": 5.0, "answers": [{"questionIndex": 0, "result": {"missingIdx": [2]}}]},
            {"aiScore": 2.5, "answers": [{"questionIndex": 0, "result": {"missingIdx": [2, 3]}}]},
        ]
        insights = evaluator.class_insights({"questions": [UNIT_STEP]}, submissions)
        self.assertEqual(insights["count"], 3)
        self.assertEqual(insights["mostMissed"][0]["label"], "What happens at t = 0")
        self.assertEqual(insights["mostMissed"][0]["percent"], 67)
        self.assertEqual(insights["clearPercent"], 33)


class EvaluatorAITests(unittest.TestCase):
    """The AI path, with the network call replaced by a fake reply."""

    def setUp(self):
        patcher = mock.patch.object(config, "ai_enabled", return_value=True)
        patcher.start()
        self.addCleanup(patcher.stop)

    def test_ai_cannot_give_more_than_the_marking_rule(self):
        reply = {"score": 10, "coveredIdx": [0, 1, 2, 3], "recoveredIdx": [2],
                 "feedback": "Good.", "teacherNote": "Needed a hint for t = 0.", "flags": []}
        with mock.patch.object(llm, "chat_json", return_value=reply):
            result = evaluator.evaluate(UNIT_STEP, "answer", "follow-up?", "reply", "en-IN")
        self.assertEqual(result["mode"], "ai")
        self.assertEqual(result["score"], 8.8)

    def test_ai_may_deduct_for_wrong_facts(self):
        reply = {"score": 6, "coveredIdx": [0, 1, 2, 3], "recoveredIdx": []}
        with mock.patch.object(llm, "chat_json", return_value=reply):
            result = evaluator.evaluate(UNIT_STEP, "answer", "follow-up?", "reply", "en-IN")
        self.assertEqual(result["score"], 6.0)
        self.assertEqual(result["clarity"], "partial")

    def test_bad_indexes_from_the_ai_are_dropped(self):
        reply = {"score": "x", "coveredIdx": [0, 0, 9, "1", None], "recoveredIdx": [5]}
        with mock.patch.object(llm, "chat_json", return_value=reply):
            result = evaluator.evaluate(UNIT_STEP, "answer", "follow-up?", "reply", "en-IN")
        self.assertEqual(result["coveredIdx"], [0, 1])
        self.assertEqual(result["recoveredIdx"], [])
        self.assertEqual(result["score"], 5.0)

    def test_falls_back_to_demo_when_the_ai_fails(self):
        with mock.patch.object(llm, "chat_json", side_effect=llm.LLMError("timeout")):
            follow = evaluator.make_followup(UNIT_STEP, "u(t) is zero for negative time", "en-IN")
            result = evaluator.evaluate(UNIT_STEP, "u(t) is zero for negative time", "q", "a", "en-IN")
        self.assertEqual(follow["mode"], "demo-fallback")
        self.assertEqual(result["mode"], "demo-fallback")
        self.assertIn("AI unavailable", result["teacherNote"])


class BusyRetryTests(unittest.TestCase):
    """Busy replies are retried, then a backup model is tried; other errors are not retried."""

    def setUp(self):
        settings = {"LLM_MODEL": "main-model", "LLM_FALLBACK_MODEL": "backup-model",
                    "LLM_API_KEY": "test-key", "LLM_TIMEOUT_SECONDS": 25.0}
        for name, value in settings.items():
            patcher = mock.patch.object(config, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        sleeper = mock.patch.object(llm.time, "sleep")
        sleeper.start()
        self.addCleanup(sleeper.stop)
        for state in (llm._thinking, llm._cooldown):
            state.clear()
            self.addCleanup(state.clear)

    @staticmethod
    def reply(status):
        response = mock.Mock(status_code=status, text="" if status == 200 else "busy")
        response.json.return_value = {"choices": [{"message": {"content": '{"ok": true}'}}]}
        return response

    def test_busy_main_model_hands_over_to_the_backup(self):
        replies = [self.reply(503), self.reply(200)]
        with mock.patch.object(llm.requests, "post", side_effect=replies) as post:
            self.assertEqual(llm.chat_json("system", "user"), {"ok": True})
        models = [call.kwargs["json"]["model"] for call in post.call_args_list]
        self.assertEqual(models, ["main-model", "backup-model"])

    def test_a_slow_model_counts_as_busy(self):
        replies = [llm.requests.Timeout(), self.reply(200)]
        with mock.patch.object(llm.requests, "post", side_effect=replies) as post:
            self.assertEqual(llm.chat_json("system", "user"), {"ok": True})
        self.assertEqual(post.call_args_list[0].kwargs["timeout"], llm.ATTEMPT_SECONDS)
        self.assertEqual(post.call_args_list[1].kwargs["json"]["model"], "backup-model")

    def test_a_broken_backup_gives_the_main_model_one_more_try(self):
        replies = [self.reply(503), self.reply(404), self.reply(200)]
        with mock.patch.object(llm.requests, "post", side_effect=replies) as post:
            self.assertEqual(llm.chat_json("system", "user"), {"ok": True})
        models = [call.kwargs["json"]["model"] for call in post.call_args_list]
        self.assertEqual(models, ["main-model", "backup-model", "main-model"])

    def test_a_bad_key_is_not_retried(self):
        bad_key = mock.Mock(status_code=400, text='{"error": {"message": "API key not valid. Please pass a valid API key."}}')
        with mock.patch.object(llm.requests, "post", return_value=bad_key) as post:
            with self.assertRaises(llm.KeyProblem):
                llm.chat_json("system", "user")
        self.assertEqual(post.call_count, 1)

    def test_a_model_that_cannot_answer_hands_over_to_the_backup(self):
        replies = [mock.Mock(status_code=404, text="model not found"), self.reply(200)]
        with mock.patch.object(llm.requests, "post", side_effect=replies) as post:
            self.assertEqual(llm.chat_json("system", "user"), {"ok": True})
        models = [call.kwargs["json"]["model"] for call in post.call_args_list]
        self.assertEqual(models, ["main-model", "backup-model"])

    def test_a_refused_thinking_level_steps_up_and_is_remembered(self):
        refused = mock.Mock(status_code=400, text='[{"error": {"code": 400, "message": "Thinking level MINIMAL '
                                                   'is not supported for this model. Please retry with other thinking level."}}]')
        replies = [refused, self.reply(200), self.reply(200)]
        with mock.patch.object(llm.requests, "post", side_effect=replies) as post:
            self.assertEqual(llm.chat_json("system", "user"), {"ok": True})
            self.assertEqual(llm.chat_json("system", "user again"), {"ok": True})
        levels = [call.kwargs["json"].get("reasoning_effort") for call in post.call_args_list]
        models = [call.kwargs["json"]["model"] for call in post.call_args_list]
        self.assertEqual(levels, ["minimal", "low", "low"])  # the second question goes straight to "low"
        self.assertEqual(models, ["main-model", "main-model", "main-model"])

    def test_out_of_quota_model_rests_while_the_next_one_answers(self):
        daily = mock.Mock(status_code=429, text='[{"error": {"code": 429, "message": "You exceeded your current quota", '
                                                '"details": [{"quotaId": "GenerateRequestsPerDayPerProjectPerModel-FreeTier"}]}}]')
        replies = [daily, self.reply(200), self.reply(200)]
        with mock.patch.object(llm.requests, "post", side_effect=replies) as post:
            self.assertEqual(llm.chat_json("system", "user"), {"ok": True})
            self.assertEqual(llm.chat_json("system", "next question"), {"ok": True})
        models = [call.kwargs["json"]["model"] for call in post.call_args_list]
        self.assertEqual(models, ["main-model", "backup-model", "backup-model"])  # no wasted call on the resting model

    def test_the_error_names_every_model_that_failed(self):
        limited = mock.Mock(status_code=429, text='{"error": {"message": "Please retry in 20s."}}')
        with mock.patch.object(llm.requests, "post", return_value=limited):
            with self.assertRaises(llm.LLMError) as caught:
                llm.chat_json("system", "user")
        self.assertIn("main-model: rate limit, retry in 20s", str(caught.exception))
        self.assertIn("backup-model: rate limit, retry in 20s", str(caught.exception))

    def test_gives_up_when_the_backup_is_busy_too(self):
        with mock.patch.object(llm.requests, "post", return_value=self.reply(503)) as post:
            with self.assertRaises(llm.LLMError):
                llm.chat_json("system", "user")
        self.assertEqual(post.call_count, 3)


class TranscribeClientTests(unittest.TestCase):
    def setUp(self):
        for state in (llm._thinking, llm._cooldown):
            state.clear()
            self.addCleanup(state.clear)

    def test_transcription_tries_the_light_model_first(self):
        reply = mock.Mock(status_code=200, text="")
        reply.json.return_value = {"choices": [{"message": {"content": "words"}}]}
        with mock.patch.object(config, "LLM_TRANSCRIBE_MODEL", "light-model"), \
                mock.patch.object(llm.requests, "post", return_value=reply) as post:
            llm.transcribe("UklGRg==", "en-IN")
        self.assertEqual(post.call_args.kwargs["json"]["model"], "light-model")

    def test_audio_is_sent_as_input_audio_wav(self):
        reply = mock.Mock(status_code=200, text="")
        reply.json.return_value = {"choices": [{"message": {"content": "u of t is zero for negative time"}}]}
        with mock.patch.object(llm.requests, "post", return_value=reply) as post:
            text = llm.transcribe("UklGRg==", "en-IN")
        self.assertEqual(text, "u of t is zero for negative time")
        content = post.call_args.kwargs["json"]["messages"][0]["content"]
        self.assertEqual(content[1]["type"], "input_audio")
        self.assertEqual(content[1]["input_audio"]["format"], "wav")

    def test_a_long_recording_gets_more_time_than_a_text_reply(self):
        reply = mock.Mock(status_code=200, text="")
        reply.json.return_value = {"choices": [{"message": {"content": "words"}}]}
        with mock.patch.object(config, "LLM_TIMEOUT_SECONDS", 40.0), \
                mock.patch.object(llm.requests, "post", return_value=reply) as post:
            llm.transcribe("UklGRg==", "hi-IN")
        self.assertEqual(post.call_args.kwargs["timeout"], llm.TRANSCRIBE_ATTEMPT_SECONDS)

    def test_gemini_keeps_its_default_temperature(self):
        reply = mock.Mock(status_code=200, text="")
        reply.json.return_value = {"choices": [{"message": {"content": '{"ok": true}'}}]}
        gemini = "https://generativelanguage.googleapis.com/v1beta/openai/"
        with mock.patch.object(config, "LLM_BASE_URL", gemini), \
                mock.patch.object(llm.requests, "post", return_value=reply) as post:
            llm.chat_json("system", "user")
        payload = post.call_args.kwargs["json"]
        self.assertNotIn("temperature", payload)  # Google: below 1.0 can cause looping
        self.assertEqual(payload["reasoning_effort"], "minimal")


class JsonParsingTests(unittest.TestCase):
    def test_reads_json_inside_code_fences(self):
        text = 'Sure!\n```json\n{"followUp": "Why?", "coveredIdx": [1]}\n```'
        self.assertEqual(llm.parse_json_block(text), {"followUp": "Why?", "coveredIdx": [1]})

    def test_rejects_replies_without_json(self):
        with self.assertRaises(llm.LLMError):
            llm.parse_json_block("I cannot help with that.")


class ApiTests(unittest.TestCase):
    def setUp(self):
        self.client = webapp.app.test_client()

    def post(self, url, body):
        return self.client.post(url, data=json.dumps(body), content_type="application/json")

    def first_assignment(self):
        return self.client.get("/api/assignments").get_json()["assignments"][0]

    def test_pages_and_health_work_without_keys(self):
        for path in ("/", "/student", "/teacher"):
            with self.client.get(path) as response:
                self.assertEqual(response.status_code, 200, path)
        health = self.client.get("/api/health").get_json()
        self.assertEqual(health["mode"], "demo")

    def test_seed_data_is_loaded(self):
        titles = [a["title"] for a in self.client.get("/api/assignments").get_json()["assignments"]]
        self.assertIn("Unit Step Function", titles)

    def test_full_student_flow(self):
        assignment = self.first_assignment()
        answer = "u(t) is zero when t is negative and one when t is positive. It represents a switch turning on."
        follow = self.post("/api/followup", {"assignmentId": assignment["id"], "questionIndex": 0,
                                             "answer": answer, "lang": "en-IN"})
        self.assertEqual(follow.status_code, 200)
        sub = self.post("/api/submissions", {
            "assignmentId": assignment["id"], "studentName": "Test Student", "lang": "en-IN",
            "answers": [{"questionIndex": 0, "answer": answer, "followUp": follow.get_json()["followUp"],
                         "followUpAnswer": "At zero it jumps suddenly from zero to one."}],
        })
        self.assertEqual(sub.status_code, 201)
        body = sub.get_json()
        self.assertEqual(body["aiScore"], 8.8)
        review = self.client.patch(f"/api/submissions/{body['id']}", data=json.dumps({"teacherScore": 9}),
                                   content_type="application/json")
        self.assertEqual(review.status_code, 200)
        self.assertEqual(review.get_json()["teacherScore"], 9.0)

    def test_submission_needs_every_answer(self):
        assignment = self.first_assignment()
        sub = self.post("/api/submissions", {"assignmentId": assignment["id"], "studentName": "A", "answers": []})
        self.assertEqual(sub.status_code, 400)

    def test_teacher_can_create_an_assignment(self):
        created = self.post("/api/assignments", {
            "title": "Ohm's Law", "subject": "Basic Electrical",
            "questions": [{"text": "State Ohm's law.", "keyPoints": "Definition :: voltage proportional to current"}],
        })
        self.assertEqual(created.status_code, 201)
        self.assertEqual(created.get_json()["questions"][0]["keyPoints"],
                         ["Definition :: voltage proportional to current"])

    def test_assignment_validation(self):
        self.assertEqual(self.post("/api/assignments", {"title": "", "questions": []}).status_code, 400)
        bad = self.post("/api/assignments", {"title": "X", "questions": [{"text": "Q", "keyPoints": []}]})
        self.assertEqual(bad.status_code, 400)

    def test_transcription_needs_a_key(self):
        response = self.post("/api/transcribe", {"audio": "UklGRg==", "lang": "en-IN"})
        self.assertEqual(response.status_code, 409)

    def test_transcription_with_ai(self):
        with mock.patch.object(config, "ai_enabled", return_value=True), \
                mock.patch.object(llm, "transcribe", return_value="spoken words") as transcribe:
            ok = self.post("/api/transcribe", {"audio": "UklGRg==", "lang": "hi-IN"})
            bad = self.post("/api/transcribe", {"audio": "not base64!", "lang": "en-IN"})
        self.assertEqual(ok.status_code, 200)
        self.assertEqual(ok.get_json()["text"], "spoken words")
        self.assertEqual(transcribe.call_args.args[1], "hi-IN")
        self.assertEqual(bad.status_code, 400)

    def test_typed_answers_are_flagged_for_the_teacher(self):
        assignment = self.first_assignment()
        sub = self.post("/api/submissions", {
            "assignmentId": assignment["id"], "studentName": "Typist", "lang": "en-IN",
            "answers": [{"questionIndex": 0, "answer": "u(t) is zero when t is negative and one when t is positive.",
                         "answerInput": "typed", "followUp": "Why?", "followUpAnswer": "It jumps at zero.",
                         "followUpInput": "edited"}],
        })
        self.assertEqual(sub.status_code, 201)
        item = sub.get_json()["answers"][0]
        self.assertEqual(item["answerInput"], "typed")
        self.assertIn("Typed, not spoken", item["result"]["flags"])
        self.assertIn("Edited after speaking", item["result"]["flags"])

    def test_unknown_things_return_json_404(self):
        response = self.client.get("/api/assignments/nope")
        self.assertEqual(response.status_code, 404)
        self.assertIn("error", response.get_json())


if __name__ == "__main__":
    unittest.main()
