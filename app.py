"""LearnExpress web server: the pages and a small JSON API. All the thinking is in learnexpress/.

Pages      /   /student   /teacher   /lab
Student    POST /api/vivas, POST /api/vivas/<id>/audio, POST /api/vivas/<id>/answers, GET /api/vivas/<id>
Teacher    /api/class, /api/assignments, /api/vivas/<id>/review   (a secret cookie opens the class)
Run        python app.py   (or: docker compose up)
"""
import base64
import binascii
import io
import json
import mimetypes
import os
import threading

from flask import Flask, Response, jsonify, redirect, request, send_from_directory

from learnexpress import config, examiner, insights, limits, llm, marking, samples, speech, store

# Some Windows computers call .js files text/plain, and then the browser refuses the microphone script.
mimetypes.add_type("text/javascript", ".js")

app = Flask(__name__, static_folder="static", static_url_path="")
app.json.ensure_ascii = False  # keep Hindi readable in API responses
app.config["MAX_CONTENT_LENGTH"] = 16 * 1024 * 1024

LANGUAGES = ("en-IN", "hi-IN")
INPUTS = {"voice": None, "edited": "Edited after speaking", "typed": "Typed, not spoken"}
MAX_AUDIO_BYTES = 10 * 1024 * 1024  # about 5 minutes of 16 kHz mono sound
COOKIE = "le_class"

ai_calls = limits.Bucket(config.AI_CALLS_BURST, config.AI_CALLS_PER_MINUTE)
voices = {}  # viva id -> first voiceprint; memory only, never saved


def error(message, status=400):
    return jsonify({"error": message}), status


def field(value, limit):
    return " ".join(str(value or "").split())[:limit]


def body():
    data = request.get_json(silent=True)
    return data if isinstance(data, dict) else {}


def one_of(value, allowed):
    """value if it is allowed, else the first choice. Requests can contain anything."""
    allowed = list(allowed)
    return value if value in allowed else allowed[0]


def visitor():
    """Behind a proxy such as Render's, the first address in this header is the visitor. It can be
    faked, which is fine here: it only shares out a free quota, it protects no data."""
    return (request.headers.get("X-Forwarded-For") or request.remote_addr or "?").split(",")[0].strip()


# ---------- pages ----------

def page(name):
    """An HTML page. The time of the newest change goes into the addresses of css and js (?v=...),
    so browsers can keep those files until they change."""
    files = [entry for folder in ("css", "js") for entry in os.scandir(os.path.join(app.static_folder, folder))]
    newest = int(max(entry.stat().st_mtime for entry in files))
    with open(os.path.join(app.static_folder, name), encoding="utf-8") as file:
        html = file.read().replace("?v=0", f"?v={newest}")
    return Response(html, mimetype="text/html", headers={"Cache-Control": "no-cache"})


@app.after_request
def keep_files(response):
    if response.status_code == 200 and request.endpoint == "static" and (request.args.get("v") or request.path.startswith("/fonts/")):
        response.headers["Cache-Control"] = "public, max-age=31536000, immutable"
    return response


@app.get("/")
def home_page():
    return page("index.html")


@app.get("/student")
def student_page():
    return page("student.html")


@app.get("/teacher")
def teacher_page():
    if request.args.get("key"):  # the teacher's private link: open the class, then hide the key
        found = store.find_class(request.args["key"])
        response = redirect("/teacher")
        return remember(response, found["secret"]) if found else response
    return page("teacher.html")


@app.get("/lab")
def lab_page():
    return page("lab.html")


@app.get("/api/health")
def health():
    ai = config.ai_enabled()
    return jsonify({"ok": True, "examiner": "ai" if ai else "rules", "model": config.LLM_MODEL if ai else None,
                    "speech": speech_engine(), "voiceCheck": speech.can_check_voice()})


@app.get("/api/benchmark")
def benchmark():
    """The measured numbers from eval/results, shown on the /lab page."""
    results, folder = {}, os.path.join(app.root_path, "eval", "results")
    for name in sorted(os.listdir(folder)) if os.path.isdir(folder) else []:
        if name.endswith(".json"):
            with open(os.path.join(folder, name), encoding="utf-8") as file:
                results[name[:-5]] = json.load(file)
    return jsonify(results)


# ---------- the student's viva ----------

def step(assignment, viva):
    """What the student should see next."""
    state = viva["body"]
    if viva["done"]:
        return {"kind": "done"}
    pending = state.get("pending")
    questions = assignment["questions"]
    return {"kind": "followup" if pending else "question", "text": (pending or questions[state["index"]])["text"],
            "index": state["index"], "questions": len(questions),
            "followup": len(state["states"][state["index"]]["turns"]) if pending else 0,
            "followups": assignment["followups"]}


@app.get("/api/open/<assignment_id>")
def open_assignment(assignment_id):
    """What a student may know before starting. The marking guide is never sent."""
    item = store.get_assignment(assignment_id)
    if not item:
        return error("This link doesn't open an assignment. Ask your teacher for a new one.", 404)
    return jsonify({"id": item["id"], "title": item["title"], "subject": item["subject"],
                    "questions": len(item["questions"]), "followups": item["followups"]})


@app.post("/api/vivas")
def start_viva():
    data = body()
    assignment = store.get_assignment(field(data.get("assignmentId"), 40))
    if not assignment:
        return error("Assignment not found", 404)
    name = field(data.get("student"), 80)
    if not name:
        return error("Please enter your name.")
    lang = one_of(data.get("lang"), LANGUAGES)
    content = {"index": 0, "states": [examiner.new_state(q) for q in assignment["questions"]], "results": [], "pending": None}
    viva_id = store.add_viva(assignment["id"], {"student": name, "roll": field(data.get("roll"), 40), "lang": lang,
                                                "body": content})
    return jsonify({"id": viva_id, "title": assignment["title"], "subject": assignment["subject"],
                    "step": step(assignment, store.get_viva(viva_id))}), 201


def speech_engine():
    """Who writes down the audio: "ai" (cloud), "edge" (this machine) or "browser" (live captions)."""
    if config.ai_enabled() and config.SPEECH != "edge":
        return "ai"
    return "edge" if speech.can_transcribe() else "browser"


@app.post("/api/vivas/<viva_id>/audio")
def hear_audio(viva_id):
    """Turn one recording into text, and compare the voice with the first answer."""
    viva = store.get_viva(viva_id)
    if not viva or viva["done"]:
        return error("This viva is not open.", 404)
    return write_down(viva["lang"], viva_id)


@app.post("/api/dictate")
def dictate():
    """The same for a teacher who dictates a question."""
    if not current_class():
        return error("Open your class first.", 403)
    return write_down(one_of(body().get("lang"), LANGUAGES), None)


def write_down(lang, viva_id):
    engine = speech_engine()
    if engine == "browser":
        return error("No speech model here; the browser's live captions are used.", 409)
    try:
        audio = base64.b64decode(str(body().get("audio") or ""), validate=True)
    except (binascii.Error, ValueError):
        return error("The audio could not be read.")
    if not audio:
        return error("No audio received.")
    if len(audio) > MAX_AUDIO_BYTES:
        return error("The recording is too long. Please keep each answer under 5 minutes.")
    if viva_id and speech.can_check_voice():
        threading.Thread(target=check_voice, args=(viva_id, audio), daemon=True).start()
    if engine == "ai":
        if not ai_calls.allow(visitor()):
            return error("Too many recordings in a short time; the live captions are used.", 429)
        try:
            return jsonify({"text": llm.transcribe(base64.b64encode(audio).decode(), lang)[:5000], "engine": "ai"})
        except llm.LLMError as exc:
            if not speech.can_transcribe():
                return error(f"AI transcription failed: {exc}", 502)
    try:
        text, seconds = speech.transcribe(speech.read_wav(audio), lang)
    except Exception as exc:  # a damaged file or a model problem must not stop the viva
        app.logger.exception("edge transcription failed")
        return error(f"Transcription failed: {exc.__class__.__name__}", 502)
    return jsonify({"text": text[:5000], "engine": "edge", "seconds": round(seconds, 2)})


def check_voice(viva_id, audio):
    """Runs in the background. The first recording is remembered in memory, later ones are compared."""
    try:
        print_now = speech.voiceprint(speech.read_wav(audio))
        if print_now is None:
            return
        if viva_id not in voices:
            if len(voices) > 500:
                voices.pop(next(iter(voices)))
            voices[viva_id] = print_now
            return
        likeness = speech.likeness(voices[viva_id], print_now)

        def save(viva):
            lowest = min(likeness, (viva["body"].get("voice") or {}).get("likeness", 1.0))
            viva["body"]["voice"] = {"likeness": lowest, "same": lowest >= speech.SAME_VOICE}
        store.change_viva(viva_id, save)
    except Exception:
        app.logger.exception("voice check failed")


def clean_speech(raw):
    """Numbers measured on the student's own device by the speech detector (audio_core/vad.c)."""
    raw = raw if isinstance(raw, dict) else {}
    result = {}
    for key, top in (("seconds", 600), ("talk", 600), ("pauses", 500), ("longest", 600), ("snr", 90), ("clipped", 100)):
        try:
            value = float(raw[key])
        except (KeyError, TypeError, ValueError):
            continue
        if value >= 0:  # also drops "nan", which would break the teacher's page
            result[key] = round(min(value, top), 1)
    return result


@app.post("/api/vivas/<viva_id>/answers")
def answer(viva_id):
    """One spoken answer in, the next question (or the result) out."""
    data = body()
    said = str(data.get("text") or "").strip()[:5000]
    if not said:
        return error("Please say your answer first.")
    viva = store.get_viva(viva_id)
    if not viva or viva["done"]:
        return error("This viva is not open.", 404)
    assignment = store.get_assignment(viva["assignment_id"])
    content, question = viva["body"], assignment["questions"][viva["body"]["index"]]
    state, pending = content["states"][content["index"]], content.get("pending") or {}
    turns_before = len(state["turns"])

    use_ai = config.ai_enabled() and ai_calls.allow(visitor())
    follow = examiner.hear(question, state, said, viva["lang"], assignment["followups"], pending.get("text"),
                           pending.get("idea"), use_ai=use_ai)
    turn = state["turns"][-1]
    turn["input"] = one_of(data.get("input"), INPUTS)
    turn["speech"] = clean_speech(data.get("speech"))
    if turn.get("problem"):
        app.logger.warning("AI reader failed, rules used: %s", turn["problem"])

    result = None
    if follow is None:
        result = examiner.finish(question, state, viva["lang"])
        result["flags"] += list(dict.fromkeys(INPUTS[t["input"]] for t in state["turns"] if INPUTS[t["input"]]))

    def save(fresh):
        if fresh["done"] or len(fresh["body"]["states"][content["index"]]["turns"]) != turns_before:
            return False  # the same answer arrived twice
        fresh["body"]["states"][content["index"]] = state
        fresh["body"]["pending"] = follow
        if result:
            fresh["body"]["results"].append(result)
            if content["index"] + 1 == len(assignment["questions"]):
                fresh["done"] = 1
                fresh["score"] = marking.round_marks(sum(r["score"] for r in fresh["body"]["results"]) / len(assignment["questions"]))
            else:
                fresh["body"]["index"] += 1
        return True

    if not store.change_viva(viva_id, save):
        return error("This answer was already received.", 409)
    fresh = store.get_viva(viva_id)
    heard = {i for t in state["turns"] for i, r in enumerate(t["readings"]) if r["status"] == "explained"}
    reply = {"step": step(assignment, fresh), "heard": len(heard), "ideas": len(question["ideas"])}
    if fresh["done"]:
        reply["result"] = student_view(assignment, fresh)
    return jsonify(reply)


def student_view(assignment, viva):
    """The result page. Now that the viva is over, the student may see what a full answer contains."""
    questions = []
    for question, result, state in zip(assignment["questions"], viva["body"]["results"], viva["body"]["states"]):
        ideas = []
        for i, idea in enumerate(question["ideas"]):
            quote = ""
            for turn in state["turns"]:
                reading = turn["readings"][i]
                if reading["status"] == "explained" and reading["end"] > reading["start"]:
                    quote = quote or turn["answer"][reading["start"]:reading["end"]]
            ended = insights.final_outcome(result, i)
            ideas.append({"title": idea["title"], "outcome": ended, "share": marking.OUTCOMES[ended][0], "quote": quote,
                          "example": example(idea, viva["lang"])})
        questions.append({"text": question["text"], "score": result["score"], "ideas": ideas, "feedback": result["feedback"]})
    review = viva["body"].get("review") or {}
    return {"id": viva["id"], "student": viva["student"], "lang": viva["lang"], "title": assignment["title"],
            "assignmentId": assignment["id"], "score": viva["score"], "level": marking.level(viva["score"]),
            "final": review.get("score"), "note": review.get("note", ""), "questions": questions}


def example(idea, lang):
    """One way to say the idea, in the student's script if the teacher gave one."""
    hindi = [p for p in idea["say"] if any("ऀ" <= c <= "ॿ" for c in p)]
    latin = [p for p in idea["say"] if p not in hindi]
    return ((hindi or latin) if lang == "hi-IN" else (latin or hindi))[0]


@app.get("/api/vivas/<viva_id>")
def viva_result(viva_id):
    viva = store.get_viva(viva_id)
    if not viva:
        return error("This result doesn't exist any more.", 404)
    assignment = store.get_assignment(viva["assignment_id"])
    if not viva["done"]:
        return jsonify({"id": viva["id"], "title": assignment["title"], "subject": assignment["subject"],
                        "lang": viva["lang"], "step": step(assignment, viva)})
    return jsonify({"step": {"kind": "done"}, "result": student_view(assignment, viva)})


# ---------- the teacher's class ----------

def current_class():
    return store.find_class(request.cookies.get(COOKIE))


def remember(response, secret):
    response.set_cookie(COOKIE, secret, max_age=180 * 24 * 3600, httponly=True, samesite="Lax",
                        secure=request.headers.get("X-Forwarded-Proto", request.scheme) == "https")
    return response


def class_view(room):
    return {"name": room["name"], "demo": bool(room["demo"]), "key": room["secret"],
            "assignments": [{"id": a["id"], "title": a["title"], "subject": a["subject"], "answers": a["answers"],
                             "questions": len(a["questions"])} for a in store.list_assignments(room["id"])]}


@app.get("/api/class")
def my_class():
    """The visitor's class. A new visitor gets a practice class with sample students (not with ?peek=1)."""
    room = current_class()
    if room:
        return jsonify(class_view(room))
    if request.args.get("peek"):
        return jsonify(None)
    room = store.create_class("Practice class", demo=True, content=samples.content())
    return remember(jsonify(class_view(room)), room["secret"])


@app.post("/api/class")
def new_class():
    """An empty class for a real teacher."""
    name = field(body().get("name"), 80)
    if not name:
        return error("Give your class a name.")
    room = store.create_class(name)
    return remember(jsonify(class_view(room)), room["secret"]), 201


def owned(assignment_id):
    """The assignment, only if it belongs to the teacher who is asking."""
    room, item = current_class(), store.get_assignment(assignment_id)
    return item if room and item and item["class_id"] == room["id"] else None


@app.post("/api/assignments")
def create_assignment():
    room = current_class()
    if not room:
        return error("Open your class first.", 403)
    data = body()
    title = field(data.get("title"), 120)
    if not title:
        return error("Please add a title.")
    raw = data.get("questions")
    if not isinstance(raw, list) or not 1 <= len(raw) <= 5:
        return error("Add between 1 and 5 questions.")
    questions = []
    for number, item in enumerate(raw, start=1):
        item = item if isinstance(item, dict) else {}
        text = field(item.get("text"), 600)
        if not text:
            return error(f"Question {number} is empty.")
        try:
            ideas = marking.clean_ideas(item.get("ideas"))
        except ValueError as exc:
            return error(f"Question {number}: {exc}")
        questions.append({"text": text, "co": field(item.get("co"), 12), "ideas": ideas})
    try:
        followups = min(3, max(1, int(data.get("followups", 2))))
    except (TypeError, ValueError):
        followups = 2
    new_id = store.add_assignment(room["id"], {"title": title, "subject": field(data.get("subject"), 80),
                                               "followups": followups, "questions": questions})
    return jsonify({"id": new_id}), 201


@app.delete("/api/assignments/<assignment_id>")
def remove_assignment(assignment_id):
    if not owned(assignment_id):
        return error("Assignment not found", 404)
    store.delete_assignment(assignment_id)
    return jsonify({"ok": True})


@app.get("/api/assignments/<assignment_id>/results")
def results(assignment_id):
    assignment = owned(assignment_id)
    if not assignment:
        return error("Assignment not found", 404)
    vivas = store.list_vivas(assignment_id)
    for viva in vivas:
        viva["final"] = insights.final_score(viva)
        viva["level"] = marking.level(viva["final"])
    return jsonify({"assignment": assignment, "vivas": vivas, "insights": insights.for_class(assignment, vivas),
                    "outcomes": {name: {"share": share, "text": text} for name, (share, text) in marking.OUTCOMES.items()}})


@app.post("/api/vivas/<viva_id>/review")
def review(viva_id):
    """The teacher has the last word: correct single ideas, set the final marks, leave a note."""
    viva = store.get_viva(viva_id)
    if not viva or not viva["done"] or not owned(viva["assignment_id"]):
        return error("Viva not found", 404)
    data = body()
    score = data.get("score")
    if score not in (None, ""):
        try:
            score = float(score)
        except (TypeError, ValueError):
            score = -1.0
        if not 0 <= score <= 10:
            return error("Final marks must be a number from 0 to 10.")
        score = marking.round_marks(score)
    allowed = ["own", "partial", "wrong", "missed"]
    corrections = data.get("corrections") if isinstance(data.get("corrections"), dict) else {}

    def save(fresh):
        for number, changes in corrections.items():
            if not str(number).isdigit() or int(number) >= len(fresh["body"]["results"]) or not isinstance(changes, dict):
                continue
            result = fresh["body"]["results"][int(number)]
            kept = {i: o for i, o in changes.items()
                    if str(i).isdigit() and int(i) < len(result["outcomes"]) and o in allowed}
            result["corrected"] = {i: o for i, o in kept.items()
                                   if marking.OUTCOMES[o][0] != marking.OUTCOMES[result["outcomes"][int(i)]][0]
                                   or (o == "wrong") != (result["outcomes"][int(i)] == "wrong")}
            result["score"] = marking.marks([insights.final_outcome(result, i) for i in range(len(result["outcomes"]))])
        fresh["score"] = marking.round_marks(sum(r["score"] for r in fresh["body"]["results"]) / len(fresh["body"]["results"]))
        fresh["body"]["review"] = {"score": None if score in (None, "") else score,
                                   "note": field(data.get("note"), 300), "at": store.now_iso()}
    store.change_viva(viva_id, save)
    return jsonify({"ok": True})


@app.get("/api/assignments/<assignment_id>/labels")
def labels(assignment_id):
    """Reviewed answers in the format of eval/answers.jsonl: every correction makes the benchmark better."""
    assignment = owned(assignment_id)
    if not assignment:
        return error("Assignment not found", 404)
    lines = []
    status = {1.0: "explained", 0.5: "partial"}
    for viva in store.list_vivas(assignment_id):
        if not (viva["body"].get("review") or {}).get("at"):
            continue
        for number, (state, result) in enumerate(zip(viva["body"]["states"], viva["body"]["results"])):
            gold = [insights.final_outcome(result, i) for i in range(len(result["outcomes"]))]
            lines.append(json.dumps({
                "id": f"{viva['id']}-{number}", "q": f"{assignment_id}-{number}", "lang": viva["lang"][:2], "kind": "real",
                "text": " ".join(t["answer"] for t in state["turns"]),
                "gold": ["wrong" if o == "wrong" else status.get(marking.OUTCOMES[o][0], "absent") for o in gold],
            }, ensure_ascii=False))
    return Response("\n".join(lines) + "\n", mimetype="application/x-ndjson",
                    headers={"Content-Disposition": "attachment; filename=labels.jsonl"})


@app.post("/api/draft")
def draft():
    """The AI suggests a marking guide for a question. The teacher edits it before saving."""
    if not current_class():
        return error("Open your class first.", 403)
    question = field(body().get("question"), 600)
    if len(question) < 8:
        return error("Write the question first.")
    if not config.ai_enabled():
        return error("Suggestions need the AI examiner. You can still write the key ideas yourself.", 409)
    if not ai_calls.allow(visitor()):
        return error("Too many AI requests. Please wait a minute.", 429)
    try:
        data = llm.chat_json(
            "You help Indian college teachers write marking guides. Reply with one JSON object and nothing else.",
            f"QUESTION: {question}\n\nList the 3 to 5 key ideas a good spoken answer must explain. For each: a short "
            "title of 2 to 5 words that does not give the answer away, 3 or 4 short ways a student may say it (simple "
            "English, one of them in Hindi with Devanagari), and 1 or 2 common mistakes as short false statements.\n"
            'Return {"ideas": [{"title": "...", "say": ["...", "..."], "mistakes": ["..."]}]}')
        return jsonify({"ideas": marking.clean_ideas(data.get("ideas"))})
    except (llm.LLMError, ValueError) as exc:
        return error(f"The AI could not suggest ideas just now: {exc}", 502)


@app.get("/api/assignments/<assignment_id>/qr.svg")
def qr(assignment_id):
    """The student link as a QR code, to show on the classroom projector."""
    if not store.get_assignment(assignment_id):
        return error("Assignment not found", 404)
    import segno
    scheme = request.headers.get("X-Forwarded-Proto", request.scheme)
    out = io.BytesIO()
    segno.make(f"{scheme}://{request.host}/student?a={assignment_id}", error="m").save(
        out, kind="svg", scale=8, border=2, dark="#12332b", light="#ffffff", xmldecl=False)
    return Response(out.getvalue(), mimetype="image/svg+xml", headers={"Cache-Control": "private, max-age=3600"})


# ---------- errors ----------

@app.errorhandler(404)
def not_found(_):
    if request.path.startswith("/api/"):
        return error("Not found", 404)
    return send_from_directory(app.static_folder, "index.html"), 404


@app.errorhandler(413)
def too_large(_):
    return error("The recording is too long. Please keep each answer under 5 minutes.", 413)


@app.errorhandler(500)
def server_error(_):
    return error("Something went wrong on the server. Please try again.", 500)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=config.PORT, debug=False, threaded=True)
