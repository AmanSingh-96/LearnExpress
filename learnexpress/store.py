"""A tiny JSON-file database: one file (data/db.json) holds everything.

Good enough for a prototype and easy to read. Every write goes to a temp file
first and is then swapped in, so a crash never leaves a half-written file.
"""
import json
import os
import shutil
import threading
import uuid
from datetime import datetime, timedelta, timezone

from . import config, evaluator
from .seed_data import SAMPLE_SUBMISSIONS, SEED_ASSIGNMENTS

_lock = threading.Lock()


def _db_file():
    return os.path.join(config.DATA_DIR, "db.json")


def now_iso(minutes_ago=0):
    moment = datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)
    return moment.isoformat(timespec="seconds")


def new_id(prefix):
    return f"{prefix}_{uuid.uuid4().hex[:8]}"


def _read():
    path = _db_file()
    if not os.path.exists(path):
        return None
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except (json.JSONDecodeError, OSError):
        # Keep the broken file for inspection and start clean instead of crashing.
        shutil.copy(path, path + ".broken")
        return None


def _write(db):
    os.makedirs(config.DATA_DIR, exist_ok=True)
    tmp = _db_file() + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(db, f, ensure_ascii=False, indent=2)
    os.replace(tmp, _db_file())


def init():
    """Create the database with demo assignments and clearly-marked sample
    answers the first time the app starts."""
    with _lock:
        if _read() is not None:
            return
        db = {"assignments": [], "submissions": []}
        for order, item in enumerate(SEED_ASSIGNMENTS):
            db["assignments"].append(
                {**item, "id": new_id("asg"), "createdAt": now_iso(minutes_ago=60 + order), "seeded": True}
            )
        for order, sample in enumerate(SAMPLE_SUBMISSIONS):
            db["submissions"].append(_sample_submission(db, sample, order))
        db["submissions"] = [s for s in db["submissions"] if s]
        _write(db)


def _sample_submission(db, sample, order):
    """Grade one sample answer with the offline keyword check (no API calls at startup)."""
    assignment = next((a for a in db["assignments"] if a["title"] == sample["assignmentTitle"]), None)
    if not assignment:
        return None
    question = assignment["questions"][0]
    follow = evaluator.make_followup(question, sample["answer"], sample["lang"], force_demo=True)
    answers = [{
        "answer": sample["answer"],
        "answerSeconds": 40 + 9 * order,
        "followUp": follow["followUp"],
        "followUpAnswer": sample["followUpAnswer"],
        "followUpSeconds": 15 + 4 * order,
    }]
    graded, ai_score, mode = evaluator.grade_submission(assignment, answers, sample["lang"], force_demo=True)
    return {
        "id": new_id("sub"),
        "assignmentId": assignment["id"],
        "studentName": sample["studentName"],
        "roll": sample["roll"],
        "lang": sample["lang"],
        "answers": graded,
        "aiScore": ai_score,
        "mode": mode,
        "teacherScore": None,
        "teacherNote": "",
        "sample": True,
        "createdAt": now_iso(minutes_ago=30 - order * 5),
    }


def _load():
    return _read() or {"assignments": [], "submissions": []}


def list_assignments():
    with _lock:
        db = _load()
    counts = {}
    for s in db["submissions"]:
        counts[s["assignmentId"]] = counts.get(s["assignmentId"], 0) + 1
    rows = [
        {
            "id": a["id"],
            "title": a["title"],
            "subject": a.get("subject", ""),
            "questionCount": len(a["questions"]),
            "submissionCount": counts.get(a["id"], 0),
            "createdAt": a["createdAt"],
        }
        for a in db["assignments"]
    ]
    return sorted(rows, key=lambda r: r["createdAt"], reverse=True)


def get_assignment(assignment_id):
    with _lock:
        db = _load()
    return next((a for a in db["assignments"] if a["id"] == assignment_id), None)


def add_assignment(title, subject, questions):
    item = {
        "id": new_id("asg"),
        "title": title,
        "subject": subject,
        "questions": questions,
        "createdAt": now_iso(),
        "seeded": False,
    }
    with _lock:
        db = _load()
        db["assignments"].append(item)
        _write(db)
    return item


def add_submission(submission):
    with _lock:
        db = _load()
        db["submissions"].append(submission)
        _write(db)
    return submission


def list_submissions(assignment_id):
    with _lock:
        db = _load()
    rows = [s for s in db["submissions"] if s["assignmentId"] == assignment_id]
    return sorted(rows, key=lambda s: s["createdAt"], reverse=True)


def update_submission(submission_id, changes):
    with _lock:
        db = _load()
        for s in db["submissions"]:
            if s["id"] == submission_id:
                s.update(changes)
                _write(db)
                return s
    return None
