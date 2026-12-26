"""The whole app through its web API: students, teachers, permissions, and the AI over real HTTP."""
import base64
import io
import json
import re
import unittest
import wave
from unittest import mock

import app as webapp
from learnexpress import config, limits, llm, store

from .fake_llm import FakeLLM, is_audio

GOOD = ("u(t) is zero for negative time and one for positive time. There is a sudden jump from zero to one "
        "at t equals zero. It represents a switch turning on.")


def silence(seconds=1.0, rate=16000):
    out = io.BytesIO()
    with wave.open(out, "wb") as file:
        file.setnchannels(1)
        file.setsampwidth(2)
        file.setframerate(rate)
        file.writeframes(b"\0\0" * int(seconds * rate))
    return base64.b64encode(out.getvalue()).decode()


class AppTest(unittest.TestCase):
    def setUp(self):
        self.teacher = webapp.app.test_client()  # each client keeps its own cookies, like a browser
        self.student = webapp.app.test_client()
        self.room = self.teacher.get("/api/class").get_json()
        fresh = mock.patch.object(webapp, "ai_calls", limits.Bucket(1000, 60))
        fresh.start()
        self.addCleanup(fresh.stop)

    def assignment(self, title="Unit Step Function"):
        return next(a["id"] for a in self.room["assignments"] if a["title"] == title)

    def start(self, assignment=None, **extra):
        return self.student.post("/api/vivas", json={"assignmentId": assignment or self.assignment(), "student": "Asha", **extra}).get_json()

    def answer(self, viva, text, **extra):
        return self.student.post(f"/api/vivas/{viva}/answers", json={"text": text, **extra})

    def finish(self, *answers, **extra):
        viva = self.start(**extra)["id"]
        for text in answers:
            reply = self.answer(viva, text).get_json()
        self.assertEqual(reply["step"]["kind"], "done")
        return viva, reply["result"]


class PageTests(AppTest):
    def test_pages_and_health_without_any_setup(self):
        for path in ("/", "/student", "/teacher", "/lab"):
            with self.student.get(path) as response:
                self.assertEqual(response.status_code, 200, path)
                self.assertIn(b"LearnExpress", response.data)
        health = self.student.get("/api/health").get_json()
        self.assertEqual((health["examiner"], health["speech"], health["voiceCheck"]), ("rules", "browser", False))

    def test_the_lab_page_gets_the_measured_numbers(self):
        self.assertGreater(self.student.get("/api/benchmark").get_json()["examiner"]["now"]["f1"], 0.9)

    def test_browsers_keep_files_until_they_change(self):
        address = re.search(r"/js/common\.js\?v=[1-9]\d+", self.student.get("/lab").get_data(as_text=True)).group(0)
        for path, kept in ((address, True), ("/fonts/anek-latin.woff2", True), ("/js/common.js", False), ("/lab", False)):
            with self.student.get(path) as response:
                self.assertEqual("immutable" in response.headers["Cache-Control"], kept, path)

    def test_scripts_are_served_as_javascript(self):
        with self.student.get("/js/mic-worklet.js") as response:
            self.assertEqual(response.mimetype, "text/javascript")  # or the browser refuses the microphone

    def test_unknown_addresses(self):
        self.assertEqual(self.student.get("/api/nothing").status_code, 404)
        with self.student.get("/nothing") as response:
            self.assertEqual(response.status_code, 404)


class StudentTests(AppTest):
    def test_a_whole_viva(self):
        viva = self.start(roll="7")
        self.assertEqual(viva["step"]["kind"], "question")
        reply = self.answer(viva["id"], "u(t) is zero for negative time. It is one for positive time. It represents a switch turning on.",
                            speech={"seconds": 12, "snr": "31.27", "pauses": "nan", "longest": -3, "hack": 1}).get_json()
        self.assertEqual((reply["step"]["kind"], reply["step"]["followup"], reply["heard"], reply["ideas"]), ("followup", 1, 3, 4))
        reply = self.answer(viva["id"], "There is a sudden jump from zero to one.").get_json()
        self.assertEqual(reply["step"]["kind"], "done")
        self.assertEqual(reply["result"]["score"], 8.8)
        ideas = reply["result"]["questions"][0]["ideas"]
        self.assertEqual([i["outcome"] for i in ideas], ["own", "own", "helped", "own"])
        self.assertIn("sudden jump", ideas[2]["quote"])
        # The same page works later from its address, and the teacher sees what the device measured.
        self.assertEqual(self.student.get(f"/api/vivas/{viva['id']}").get_json()["result"]["score"], 8.8)
        seen = self.teacher.get(f"/api/assignments/{self.assignment()}/results").get_json()["vivas"][0]
        self.assertEqual(seen["body"]["states"][0]["turns"][0]["speech"], {"seconds": 12.0, "snr": 31.3})

    def test_the_marking_guide_stays_hidden_until_the_end(self):
        viva = self.start()
        seen = json.dumps([viva, self.student.get(f"/api/open/{self.assignment()}").get_json(),
                           self.answer(viva["id"], "I don't know, sir.").get_json(),
                           self.student.get(f"/api/vivas/{viva['id']}").get_json()])
        self.assertNotIn("negative time", seen.lower().replace("value for negative time", ""))  # the title may be asked about
        self.assertNotIn("mistakes", seen)

    def test_a_closed_tab_loses_nothing(self):
        viva = self.start()
        step = self.answer(viva["id"], "It is zero for negative time.").get_json()["step"]
        self.assertEqual(self.student.get(f"/api/vivas/{viva['id']}").get_json()["step"], step)

    def test_the_same_answer_twice_counts_once(self):
        viva = self.start()["id"]
        state = store.get_viva(viva)
        self.assertEqual(self.answer(viva, GOOD).status_code, 200)
        with mock.patch.object(store, "get_viva", return_value=state):  # the second tap arrived before the first was saved
            self.assertEqual(self.answer(viva, GOOD).status_code, 409)
        self.assertEqual(len(store.get_viva(viva)["body"]["states"][0]["turns"]), 1)

    def test_bad_input(self):
        self.assertEqual(self.student.post("/api/vivas", json={"assignmentId": "nope", "student": "A"}).status_code, 404)
        self.assertEqual(self.student.post("/api/vivas", json={"assignmentId": self.assignment(), "student": " "}).status_code, 400)
        self.assertEqual(self.student.post("/api/vivas", data="not json").status_code, 404)
        viva = self.start()["id"]
        self.assertEqual(self.answer(viva, "   ").status_code, 400)
        self.assertEqual(self.answer("nope", "hello").status_code, 404)
        done, _ = self.finish(GOOD, "Like a fan at full speed.")
        self.assertEqual(self.answer(done, "one more thing").status_code, 404)

    def test_nonsense_never_breaks_the_server(self):
        viva, (done, _) = self.start()["id"], self.finish(GOOD, "Like a fan at full speed.")
        for value in ({}, [], [1], {"a": []}, "x", True, 1e308, None, "\x00"):
            for call in (self.start(lang=value, roll=value), self.answer(self.start()["id"], "Zero.", input=value, speech=value).get_json(),
                         self.teacher.post(f"/api/vivas/{done}/review", json={"corrections": value, "note": value}).get_json(),
                         self.teacher.post(f"/api/vivas/{viva}/review", json={"score": 5}).get_json(),
                         self.teacher.post("/api/assignments", json={"title": value, "questions": value, "followups": value}).get_json(),
                         self.teacher.post("/api/dictate", json={"lang": value, "audio": value}).get_json()):
                self.assertNotIn("Something went wrong", str(call))

    def test_two_questions_are_averaged(self):
        idea = {"title": "Colour", "say": "it is red", "mistakes": ""}
        made = self.teacher.post("/api/assignments", json={"title": "Two", "followups": 1, "questions": [
            {"text": "What colour is it?", "ideas": [idea]}, {"text": "And now?", "ideas": [idea]}]}).get_json()["id"]
        viva = self.start(made)["id"]
        self.answer(viva, "It is red.")
        step = self.answer(viva, "Like a tomato.").get_json()["step"]
        self.assertEqual((step["kind"], step["index"]), ("question", 1))
        self.answer(viva, "I don't know.")
        self.assertEqual(self.answer(viva, "No idea.").get_json()["result"]["score"], 5.0)


class TeacherTests(AppTest):
    def results(self, title="PN Junction Diode"):
        return self.teacher.get(f"/api/assignments/{self.assignment(title)}/results").get_json()

    def test_a_new_visitor_gets_a_practice_class(self):
        self.assertTrue(self.room["demo"])
        found = self.results()["insights"]
        self.assertEqual(found["count"], 9)
        reasons = " ".join(r for item in found["look"] for r in item["reasons"])
        self.assertRegex(reasons, r"\d+% the same words as Sneha Gupta")
        self.assertIn("The voice in the follow-up sounds different", reasons)
        self.assertEqual(found["courseOutcomes"][0]["co"], "CO2")

    def test_classes_are_private(self):
        stranger = webapp.app.test_client()
        diode = self.assignment("PN Junction Diode")
        viva = self.results()["vivas"][0]["id"]
        for call in (stranger.get(f"/api/assignments/{diode}/results"), stranger.get(f"/api/assignments/{diode}/labels"),
                     stranger.delete(f"/api/assignments/{diode}"), stranger.post(f"/api/vivas/{viva}/review", json={"score": 10})):
            self.assertEqual(call.status_code, 404)
        self.assertEqual(stranger.post("/api/assignments", json={"title": "x"}).status_code, 403)
        self.assertIsNone(stranger.get("/api/class?peek=1").get_json())

    def test_the_private_link_opens_the_class_on_another_device(self):
        phone = webapp.app.test_client()
        self.assertEqual(phone.get(f"/teacher?key={self.room['key']}").headers["Location"], "/teacher")  # the key leaves the address bar
        self.assertEqual(phone.get("/api/class").get_json()["key"], self.room["key"])
        self.assertIn("HttpOnly", phone.get(f"/teacher?key={self.room['key']}").headers["Set-Cookie"])

    def test_the_teacher_has_the_last_word(self):
        viva, result = self.finish("u(t) is zero for negative time.", "I don't know.", "No idea.")
        self.assertEqual(result["score"], 2.5)
        review = {"corrections": {"0": {"1": "own", "0": "own", "9": "own", "2": "magic"}}, "note": "Good, you said it in class."}
        self.assertEqual(self.teacher.post(f"/api/vivas/{viva}/review", json=review).status_code, 200)
        found = self.results("Unit Step Function")
        self.assertEqual(found["vivas"][0]["final"], 5.0)
        self.assertEqual(found["vivas"][0]["body"]["results"][0]["corrected"], {"1": "own"})  # only real changes
        self.assertEqual(found["insights"]["agreement"], {"checked": 4, "changed": 1, "percent": 75})
        self.teacher.post(f"/api/vivas/{viva}/review", json={"score": "8.26"})
        seen = self.student.get(f"/api/vivas/{viva}").get_json()["result"]
        self.assertEqual(seen["final"], 8.3)
        for bad in ("ten", "nan", "inf", 11, -1):
            self.assertEqual(self.teacher.post(f"/api/vivas/{viva}/review", json={"score": bad}).status_code, 400)

    def test_checked_answers_become_benchmark_data(self):
        viva, _ = self.finish("u(t) is zero for negative time.", "I don't know.", "No idea.")
        self.teacher.post(f"/api/vivas/{viva}/review", json={"corrections": {"0": {"3": "partial"}}})
        lines = self.teacher.get(f"/api/assignments/{self.assignment()}/labels").data.decode().splitlines()
        self.assertEqual(json.loads(lines[0])["gold"], ["explained", "absent", "absent", "partial"])

    def test_making_and_deleting_an_assignment(self):
        self.assertEqual(self.teacher.post("/api/class", json={"name": "ECE 3rd year"}).status_code, 201)
        self.assertEqual(self.teacher.get("/api/class").get_json()["assignments"], [])
        good = {"title": "Ohm's law", "followups": 99, "questions": [{"text": "State it.", "co": "CO1", "ideas": [
            {"title": "The relation", "say": "voltage is current times resistance"}]}]}
        made = self.teacher.post("/api/assignments", json=good).get_json()["id"]
        self.assertEqual(store.get_assignment(made)["followups"], 3)
        self.assertIn(b"<svg", self.teacher.get(f"/api/assignments/{made}/qr.svg").data)
        for bad in ({**good, "title": ""}, {**good, "questions": []}, {**good, "questions": [{"text": "?", "ideas": []}]},
                    {**good, "questions": [{"text": "", "ideas": good["questions"][0]["ideas"]}]}):
            self.assertEqual(self.teacher.post("/api/assignments", json=bad).status_code, 400)
        self.assertEqual(self.teacher.delete(f"/api/assignments/{made}").status_code, 200)
        self.assertEqual(self.student.get(f"/api/open/{made}").status_code, 404)

    def test_old_practice_classes_are_cleaned_up_but_real_ones_stay(self):
        real = store.create_class("Real class")
        with mock.patch.object(store, "DEMO_CLASSES_KEPT", 2):
            for _ in range(4):
                store.create_class("Practice class", demo=True)
        with store.database() as db:
            self.assertEqual(db.execute("SELECT COUNT(*) FROM classes WHERE demo = 1").fetchone()[0], 2)
        self.assertIsNotNone(store.find_class(real["secret"]))

    def test_suggestions_need_the_ai(self):
        self.assertEqual(self.teacher.post("/api/draft", json={"question": "What is Ohm's law?"}).status_code, 409)


class AITests(AppTest):
    """With a key: a pretend provider answers over real HTTP."""

    def setUp(self):
        super().setUp()
        self.ai = FakeLLM()
        self.addCleanup(self.ai.close)
        for name, value in (("LLM_API_KEY", "test-key"), ("LLM_BASE_URL", self.ai.url), ("LLM_MODEL", "pretend"),
                            ("LLM_FALLBACK_MODEL", ""), ("LLM_TRANSCRIBE_MODEL", "")):
            patcher = mock.patch.object(config, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        for state in (llm._thinking, llm._cooldown):
            state.clear()
            self.addCleanup(state.clear)

    def test_speak_read_ask_and_mark(self):
        said = "Pehle kuch nahi hota, phir origin ke baad signal poora on ho jata hai."

        def answer(request):
            if is_audio(request):
                return said
            return "```json\n" + json.dumps({
                "ideas": [{"i": 0, "status": "explained", "quote": "Pehle kuch nahi hota"},
                          {"i": 1, "status": "explained", "quote": "origin ke baad signal poora on ho jata hai"},
                          {"i": 3, "status": "explained", "quote": "it is used as a switch"}],  # never said
                "questions": {"2": "Aapne kaha signal on ho jata hai. Ye dheere hota hai ya ekdum?"}, "feedback": "Achha."}) + "\n```"
        self.ai.answer = answer
        self.assertEqual(self.student.get("/api/health").get_json()["examiner"], "ai")
        viva = self.start()["id"]
        heard = self.student.post(f"/api/vivas/{viva}/audio", json={"audio": silence()}).get_json()
        self.assertEqual(heard, {"text": said, "engine": "ai"})
        reply = self.answer(viva, heard["text"]).get_json()
        self.assertEqual(reply["heard"], 2)
        self.assertEqual(reply["step"]["text"], "Aapne kaha signal on ho jata hai. Ye dheere hota hai ya ekdum?")
        turn = store.get_viva(viva)["body"]["states"][0]["turns"][0]
        self.assertEqual((turn["reader"], turn["dropped"]), ("ai", 1))

    def test_the_viva_goes_on_when_the_ai_goes_down(self):
        self.ai.answer = lambda request: 500
        viva = self.start()["id"]
        with mock.patch.object(llm.time, "sleep"):
            reply = self.answer(viva, GOOD)
            audio = self.student.post(f"/api/vivas/{viva}/audio", json={"audio": silence()})
        self.assertEqual(reply.status_code, 200)
        self.assertEqual(reply.get_json()["heard"], 4)
        self.assertEqual(audio.status_code, 502)  # the page then keeps the live captions
        self.assertEqual(store.get_viva(viva)["body"]["states"][0]["turns"][0]["reader"], "rules")

    def test_nobody_can_use_up_the_quota(self):
        self.ai.answer = lambda request: json.dumps({"ideas": [{"i": 0, "status": "absent"}]})
        with mock.patch.object(webapp, "ai_calls", limits.Bucket(2, 0)):
            for _ in range(4):
                self.assertEqual(self.answer(self.start()["id"], GOOD).status_code, 200)
        self.assertEqual(len(self.ai.requests), 2)  # the rule reader answered the others

    def test_suggesting_a_marking_guide(self):
        self.ai.answer = lambda request: json.dumps({"ideas": [{"title": "The relation", "say": ["V is I times R"], "mistakes": []}]})
        reply = self.teacher.post("/api/draft", json={"question": "What is Ohm's law?"})
        self.assertEqual(reply.get_json()["ideas"][0]["title"], "The relation")
        self.ai.answer = lambda request: "I cannot do that"
        self.assertEqual(self.teacher.post("/api/draft", json={"question": "What is Ohm's law?"}).status_code, 502)

    def test_bad_audio(self):
        viva = self.start()["id"]
        for audio in ("", "%%%", None):
            self.assertEqual(self.student.post(f"/api/vivas/{viva}/audio", json={"audio": audio}).status_code, 400)
        self.assertEqual(self.ai.requests, [])


class BucketTests(unittest.TestCase):
    def test_tokens_drip_back(self):
        now = [0.0]
        bucket = limits.Bucket(2, 60, clock=lambda: now[0])
        self.assertEqual([bucket.allow("a") for _ in range(3)], [True, True, False])
        self.assertTrue(bucket.allow("b"))  # everyone has their own bucket
        now[0] = 1.0
        self.assertEqual([bucket.allow("a"), bucket.allow("a")], [True, False])


if __name__ == "__main__":
    unittest.main()
