"""The database: SQLite, one file (data/learnexpress.db), no server to install.

Three tables:
    classes       one per teacher. The secret in the teacher's link is the key to it.
    assignments   questions and their marking guides, as JSON
    vivas         one per student attempt: every turn, the beliefs, the result, the teacher's review

A viva is saved after every answer, so a closed tab or a restart loses nothing. WAL mode lets
the teacher read while students write.
"""
import json
import os
import secrets
import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone

from . import config

SCHEMA = """
CREATE TABLE IF NOT EXISTS classes (
    id TEXT PRIMARY KEY, secret TEXT NOT NULL UNIQUE, name TEXT NOT NULL,
    demo INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL, seen_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS assignments (
    id TEXT PRIMARY KEY, class_id TEXT NOT NULL REFERENCES classes(id) ON DELETE CASCADE,
    title TEXT NOT NULL, subject TEXT NOT NULL DEFAULT '', followups INTEGER NOT NULL DEFAULT 2,
    questions TEXT NOT NULL, created_at TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS vivas (
    id TEXT PRIMARY KEY, assignment_id TEXT NOT NULL REFERENCES assignments(id) ON DELETE CASCADE,
    student TEXT NOT NULL, roll TEXT NOT NULL DEFAULT '', lang TEXT NOT NULL DEFAULT 'en-IN',
    done INTEGER NOT NULL DEFAULT 0, score REAL, body TEXT NOT NULL,
    sample INTEGER NOT NULL DEFAULT 0, created_at TEXT NOT NULL);
CREATE INDEX IF NOT EXISTS by_class ON assignments(class_id);
CREATE INDEX IF NOT EXISTS by_assignment ON vivas(assignment_id);
"""
DEMO_CLASSES_KEPT = 300  # visitors' practice classes; the oldest ones are deleted

_ready, _lock = set(), threading.Lock()


def now_iso(minutes_ago=0):
    return (datetime.now(timezone.utc) - timedelta(minutes=minutes_ago)).isoformat(timespec="seconds")


def new_id(size=9):
    """Random and impossible to guess, because knowing a viva's id is what lets you open it."""
    return secrets.token_urlsafe(size)


@contextmanager
def database():
    """One connection per use. Everything inside the block is saved together, or not at all."""
    path = os.path.join(config.DATA_DIR, "learnexpress.db")
    os.makedirs(config.DATA_DIR, exist_ok=True)
    connection = sqlite3.connect(path, timeout=15)
    connection.row_factory = sqlite3.Row
    try:
        connection.execute("PRAGMA foreign_keys = ON")
        with _lock:
            if path not in _ready:
                connection.execute("PRAGMA journal_mode = WAL")
                connection.executescript(SCHEMA)
                _ready.add(path)
        with connection:
            yield connection
    finally:
        connection.close()


# ---------- classes ----------

def create_class(name, demo=False, content=()):
    """content: [(assignment, [viva, ...])], used to fill a visitor's practice class with samples."""
    row = {"id": new_id(6), "secret": new_id(18), "name": name, "demo": int(demo)}
    with database() as db:
        db.execute("INSERT INTO classes VALUES (:id, :secret, :name, :demo, :t, :t)", {**row, "t": now_iso()})
        for order, (assignment, vivas) in enumerate(content):
            assignment_id = _insert_assignment(db, row["id"], assignment, minutes_ago=600 + order)
            for viva in vivas:
                _insert_viva(db, assignment_id, viva, viva.get("minutesAgo", 0))
        if demo:
            db.execute("DELETE FROM classes WHERE demo = 1 AND id NOT IN "
                       "(SELECT id FROM classes WHERE demo = 1 ORDER BY seen_at DESC LIMIT ?)", (DEMO_CLASSES_KEPT,))
    return row


def find_class(secret):
    if not secret:
        return None
    with database() as db:
        row = db.execute("SELECT * FROM classes WHERE secret = ?", (secret,)).fetchone()
        if row and row["seen_at"] < now_iso(minutes_ago=60):
            db.execute("UPDATE classes SET seen_at = ? WHERE id = ?", (now_iso(), row["id"]))
    return dict(row) if row else None


# ---------- assignments ----------

def _insert_assignment(db, class_id, item, minutes_ago=0):
    assignment_id = new_id(6)
    db.execute("INSERT INTO assignments VALUES (?, ?, ?, ?, ?, ?, ?)",
               (assignment_id, class_id, item["title"], item.get("subject", ""), item.get("followups", 2),
                json.dumps(item["questions"], ensure_ascii=False), now_iso(minutes_ago)))
    return assignment_id


def add_assignment(class_id, item):
    with database() as db:
        return _insert_assignment(db, class_id, item)


def _assignment(row):
    return {**dict(row), "questions": json.loads(row["questions"])} if row else None


def get_assignment(assignment_id):
    with database() as db:
        return _assignment(db.execute("SELECT * FROM assignments WHERE id = ?", (assignment_id,)).fetchone())


def list_assignments(class_id):
    with database() as db:
        rows = db.execute("SELECT a.*, (SELECT COUNT(*) FROM vivas v WHERE v.assignment_id = a.id AND v.done = 1) "
                          "AS answers FROM assignments a WHERE class_id = ? ORDER BY created_at DESC", (class_id,))
        return [_assignment(row) for row in rows]


def delete_assignment(assignment_id):
    with database() as db:
        db.execute("DELETE FROM assignments WHERE id = ?", (assignment_id,))


# ---------- vivas ----------

def _insert_viva(db, assignment_id, viva, minutes_ago=0):
    viva_id = new_id(12)
    db.execute("INSERT INTO vivas VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
               (viva_id, assignment_id, viva["student"], viva.get("roll", ""), viva["lang"], int(viva.get("done", 0)),
                viva.get("score"), json.dumps(viva["body"], ensure_ascii=False), int(viva.get("sample", 0)),
                now_iso(minutes_ago)))
    return viva_id


def add_viva(assignment_id, viva):
    with database() as db:
        return _insert_viva(db, assignment_id, viva)


def _viva(row):
    return {**dict(row), "body": json.loads(row["body"])} if row else None


def get_viva(viva_id):
    with database() as db:
        return _viva(db.execute("SELECT * FROM vivas WHERE id = ?", (viva_id,)).fetchone())


def list_vivas(assignment_id):
    """Finished vivas, newest first."""
    with database() as db:
        rows = db.execute("SELECT * FROM vivas WHERE assignment_id = ? AND done = 1 ORDER BY created_at DESC",
                          (assignment_id,))
        return [_viva(row) for row in rows]


def change_viva(viva_id, change):
    """Read, change and write one viva in one step, so two requests cannot overwrite each other.

    change(viva) edits the dictionary in place; whatever it returns is returned here.
    """
    with database() as db:
        db.execute("BEGIN IMMEDIATE")
        viva = _viva(db.execute("SELECT * FROM vivas WHERE id = ?", (viva_id,)).fetchone())
        if viva is None:
            return None
        result = change(viva)
        db.execute("UPDATE vivas SET done = ?, score = ?, body = ? WHERE id = ?",
                   (int(viva["done"]), viva["score"], json.dumps(viva["body"], ensure_ascii=False), viva_id))
        return result
