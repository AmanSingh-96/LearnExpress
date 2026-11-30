"""LearnExpress web server: serves the pages and a small JSON API.

Pages:   /  (home)   /student   /teacher
API:     /api/health, /api/assignments, /api/followup, /api/submissions
Run:     python app.py   (or: docker compose up)
"""
from flask import Flask, jsonify, request, send_from_directory

from learnexpress import config, evaluator, store

app = Flask(__name__, static_folder="static", static_url_path="")
app.json.ensure_ascii = False  # keep Hindi readable in API responses
store.init()

LANGUAGES = {"en-IN", "hi-IN"}


def error(message, status=400):
    return jsonify({"error": message}), status


def text_field(value, limit):
    return str(value or "").strip()[:limit]


def seconds_field(value):
    try:
        return max(0, min(3600, int(float(value))))
    except (TypeError, ValueError):
        return 0


# ---------- pages ----------

@app.get("/")
def home_page():
    return send_from_directory(app.static_folder, "index.html")


@app.get("/student")
def student_page():
    return send_from_directory(app.static_folder, "student.html")


@app.get("/teacher")
def teacher_page():
    return send_from_directory(app.static_folder, "teacher.html")


# ---------- API ----------

@app.get("/api/health")
def health():
    ai = config.ai_enabled()
    return jsonify({"ok": True, "mode": "ai" if ai else "demo", "model": config.LLM_MODEL if ai else None})


@app.get("/api/assignments")
def list_assignments():
    return jsonify({"assignments": store.list_assignments()})


@app.get("/api/assignments/<assignment_id>")
def get_assignment(assignment_id):
    assignment = store.get_assignment(assignment_id)
    if not assignment:
        return error("Assignment not found", 404)
    return jsonify(assignment)


@app.post("/api/assignments")
def create_assignment():
    body = request.get_json(silent=True) or {}
    title = text_field(body.get("title"), 120)
    subject = text_field(body.get("subject"), 80)
    raw_questions = body.get("questions") or []
    if not title:
        return error("Please add a title.")
    if not isinstance(raw_questions, list) or not 1 <= len(raw_questions) <= 10:
        return error("Add between 1 and 10 questions.")

    questions = []
    for number, raw in enumerate(raw_questions, start=1):
        raw = raw if isinstance(raw, dict) else {}
        text = text_field(raw.get("text"), 600)
        points = raw.get("keyPoints") or []
        if isinstance(points, str):
            points = points.splitlines()
        points = [text_field(p, 400) for p in points if text_field(p, 400)]
        if not text:
            return error(f"Question {number} is empty.")
        if not 1 <= len(points) <= 12:
            return error(f"Question {number} needs 1 to 12 key ideas (one per line).")
        questions.append({"text": text, "keyPoints": points})

    return jsonify(store.add_assignment(title, subject, questions)), 201


def _find_question(body):
    """Shared checks for follow-up and submission requests."""
    assignment = store.get_assignment(text_field(body.get("assignmentId"), 40))
    if not assignment:
        return None, None, error("Assignment not found", 404)
    try:
        index = int(body.get("questionIndex", 0))
    except (TypeError, ValueError):
        index = -1
    if not 0 <= index < len(assignment["questions"]):
        return None, None, error("Invalid question number.")
    return assignment, index, None


@app.post("/api/followup")
def followup():
    body = request.get_json(silent=True) or {}
    assignment, index, problem = _find_question(body)
    if problem:
        return problem
    answer = text_field(body.get("answer"), 5000)
    if not answer:
        return error("Please say your answer first.")
    lang = body.get("lang") if body.get("lang") in LANGUAGES else "en-IN"
    return jsonify(evaluator.make_followup(assignment["questions"][index], answer, lang))


@app.post("/api/submissions")
def submit():
    body = request.get_json(silent=True) or {}
    assignment = store.get_assignment(text_field(body.get("assignmentId"), 40))
    if not assignment:
        return error("Assignment not found", 404)
    name = text_field(body.get("studentName"), 80)
    if not name:
        return error("Please enter your name.")
    lang = body.get("lang") if body.get("lang") in LANGUAGES else "en-IN"

    given = {}
    for item in body.get("answers") or []:
        if isinstance(item, dict):
            try:
                given[int(item.get("questionIndex"))] = item
            except (TypeError, ValueError):
                continue
    if len(given) != len(assignment["questions"]):
        return error("Answer all questions before submitting.")

    answers = []
    for index in range(len(assignment["questions"])):
        item = given.get(index) or {}
        answer = text_field(item.get("answer"), 5000)
        if not answer:
            return error(f"Question {index + 1} has no answer.")
        answers.append({
            "answer": answer,
            "answerSeconds": seconds_field(item.get("answerSeconds")),
            "followUp": text_field(item.get("followUp"), 300),
            "followUpAnswer": text_field(item.get("followUpAnswer"), 5000),
            "followUpSeconds": seconds_field(item.get("followUpSeconds")),
        })

    graded, ai_score, mode = evaluator.grade_submission(assignment, answers, lang)
    submission = {
        "id": store.new_id("sub"),
        "assignmentId": assignment["id"],
        "studentName": name,
        "roll": text_field(body.get("roll"), 40),
        "lang": lang,
        "answers": graded,
        "aiScore": ai_score,
        "mode": mode,
        "teacherScore": None,
        "teacherNote": "",
        "createdAt": store.now_iso(),
    }
    store.add_submission(submission)
    return jsonify(submission), 201


@app.get("/api/assignments/<assignment_id>/submissions")
def assignment_submissions(assignment_id):
    assignment = store.get_assignment(assignment_id)
    if not assignment:
        return error("Assignment not found", 404)
    rows = store.list_submissions(assignment_id)
    return jsonify({
        "assignment": assignment,
        "submissions": rows,
        "insights": evaluator.class_insights(assignment, rows),
    })


@app.patch("/api/submissions/<submission_id>")
def review_submission(submission_id):
    body = request.get_json(silent=True) or {}
    changes = {"teacherNote": text_field(body.get("teacherNote"), 300), "reviewedAt": store.now_iso()}
    score = body.get("teacherScore")
    if score in (None, ""):
        changes["teacherScore"] = None
    else:
        try:
            changes["teacherScore"] = round(min(10.0, max(0.0, float(score))), 1)
        except (TypeError, ValueError):
            return error("Final marks must be a number from 0 to 10.")
    updated = store.update_submission(submission_id, changes)
    if not updated:
        return error("Submission not found", 404)
    return jsonify(updated)


@app.errorhandler(404)
def not_found(_):
    if request.path.startswith("/api/"):
        return error("Not found", 404)
    return send_from_directory(app.static_folder, "index.html"), 404


@app.errorhandler(500)
def server_error(_):
    return error("Something went wrong on the server. Please try again.", 500)


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=config.PORT, debug=False)
