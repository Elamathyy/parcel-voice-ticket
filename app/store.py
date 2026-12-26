"""Small SQLite ticket store. Audio and video are never persisted."""
from contextlib import closing
from pathlib import Path
import sqlite3
import json
from datetime import datetime, timezone

DB_PATH = Path(__file__).resolve().parent.parent / "data" / "tickets.sqlite3"


def connect():
    DB_PATH.parent.mkdir(parents=True, exist_ok=True)
    connection = sqlite3.connect(DB_PATH)
    connection.row_factory = sqlite3.Row
    connection.execute("""CREATE TABLE IF NOT EXISTS tickets (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        created_at TEXT NOT NULL DEFAULT (strftime('%Y-%m-%dT%H:%M:%SZ', 'now')),
        transcript TEXT NOT NULL,
        language TEXT NOT NULL,
        summary TEXT NOT NULL,
        needs_human_review INTEGER NOT NULL DEFAULT 1
    )""")
    columns = {row["name"] for row in connection.execute("PRAGMA table_info(tickets)")}
    if "details" not in columns:
        connection.execute("ALTER TABLE tickets ADD COLUMN details TEXT")
    return connection


def as_ticket(row):
    item = dict(row)
    item["needs_human_review"] = bool(item["needs_human_review"])
    details = json.loads(item.pop("details") or "{}")
    details.setdefault("priority", "unassigned")
    details.setdefault("damage_types", [])
    details.setdefault("review_reasons", ["Legacy ticket requires review."])
    details.setdefault("generation", "legacy")
    details.setdefault("damage_model", "missing")
    for i, frame in enumerate(details.get("evidence", [])):
        frame.pop("file", None)
        frame["url"] = f"/tickets/{item['id']}/evidence/{i}"
    details.setdefault("evidence", [])
    item.update(details)
    return item


def create_ticket(transcript: str, language: str, details=None):
    details = dict(details or {})
    summary = details.pop("summary", transcript[:240] or "No speech detected. Review the upload manually.")
    review = details.pop("needs_human_review", True)
    with closing(connect()) as db, db:
        cursor = db.execute(
            "INSERT INTO tickets (transcript, language, summary, needs_human_review, details) VALUES (?, ?, ?, ?, ?)",
            (transcript, language, summary, int(review), json.dumps(details)),
        )
        row = db.execute("SELECT * FROM tickets WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return as_ticket(row)


def list_tickets():
    with closing(connect()) as db:
        return [as_ticket(row) for row in db.execute("SELECT * FROM tickets ORDER BY id DESC")]


def evidence_file(ticket_id: int, index: int):
    from .vision import EVIDENCE_DIR
    with closing(connect()) as db:
        row = db.execute("SELECT details FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
    if not row or index < 0:
        return None
    frames = json.loads(row["details"] or "{}").get("evidence", [])
    if index >= len(frames) or not frames[index].get("file"):
        return None
    path = (EVIDENCE_DIR / frames[index]["file"]).resolve()
    if not path.is_relative_to(EVIDENCE_DIR.resolve()) or not path.is_file():
        return None
    return path


def review_ticket(ticket_id: int, priority: str, note: str):
    with closing(connect()) as db, db:
        row = db.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone()
        if not row:
            return None
        details = json.loads(row["details"] or "{}")
        details["priority"] = priority
        details["human_review"] = {"note": note, "reviewed_at": datetime.now(timezone.utc).isoformat()}
        db.execute("UPDATE tickets SET needs_human_review = 0, details = ? WHERE id = ?",
                   (json.dumps(details), ticket_id))
        return as_ticket(db.execute("SELECT * FROM tickets WHERE id = ?", (ticket_id,)).fetchone())
