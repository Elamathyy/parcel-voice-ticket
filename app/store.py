"""Small SQLite ticket store. Audio and video are never persisted."""
from contextlib import closing
from pathlib import Path
import sqlite3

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
    return connection


def as_ticket(row):
    item = dict(row)
    item["needs_human_review"] = bool(item["needs_human_review"])
    return item


def create_ticket(transcript: str, language: str):
    # A short extract is a placeholder until structured LLM generation in Phase 3.
    summary = transcript[:240] or "No speech detected. Review the upload manually."
    with closing(connect()) as db, db:
        cursor = db.execute(
            "INSERT INTO tickets (transcript, language, summary) VALUES (?, ?, ?)",
            (transcript, language, summary),
        )
        row = db.execute("SELECT * FROM tickets WHERE id = ?", (cursor.lastrowid,)).fetchone()
        return as_ticket(row)


def list_tickets():
    with closing(connect()) as db:
        return [as_ticket(row) for row in db.execute("SELECT * FROM tickets ORDER BY id DESC")]
