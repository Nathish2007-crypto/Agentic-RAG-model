"""Long-term memory: saves every question and answer in a local SQLite file,
and finds related past questions so the agent can build on earlier answers."""
import json
import re
import sqlite3
from datetime import datetime, timezone
from pathlib import Path

DB_FILE = Path(__file__).resolve().parent.parent / "memory.db"

STOPWORDS = {
    "what", "which", "when", "where", "this", "that", "there", "their", "they", "with",
    "from", "have", "been", "were", "does", "about", "project", "repo", "repository",
    "recently", "latest", "some", "tell", "show", "give", "anything", "into", "your",
}


def _connect():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute("""
        CREATE TABLE IF NOT EXISTS memories (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            repo TEXT NOT NULL,
            question TEXT NOT NULL,
            answer TEXT NOT NULL,
            plan TEXT NOT NULL,
            created_at TEXT NOT NULL
        )
    """)
    return conn


def _keywords(text):
    words = re.findall(r"[a-z0-9][a-z0-9.\-]{3,}", text.lower())
    return {w for w in words if w not in STOPWORDS}


def save(repo, question, answer, plan):
    with _connect() as conn:
        conn.execute(
            "INSERT INTO memories (repo, question, answer, plan, created_at) VALUES (?, ?, ?, ?, ?)",
            (repo.lower(), question, answer, json.dumps(plan),
             datetime.now(timezone.utc).isoformat(timespec="seconds")),
        )


def recent(repo, limit=8):
    """Latest questions asked about this repo, newest first. Repeats show once."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT MAX(id) AS id, question, MAX(created_at) AS created_at FROM memories "
            "WHERE repo = ? GROUP BY lower(trim(question)) ORDER BY id DESC LIMIT ?",
            (repo.lower(), limit),
        ).fetchall()
    return [dict(r) for r in rows]


def related(repo, question, limit=3):
    """Past answers about this repo that share keywords with the new question."""
    with _connect() as conn:
        rows = conn.execute(
            "SELECT id, question, answer, created_at FROM memories "
            "WHERE repo = ? ORDER BY id DESC LIMIT 50",
            (repo.lower(),),
        ).fetchall()

    wanted = _keywords(question)
    scored, seen = [], set()
    for r in rows:  # newest first, so we keep the latest answer to each question
        key = r["question"].strip().lower()
        if key in seen:
            continue
        seen.add(key)
        overlap = len(wanted & _keywords(r["question"]))
        if overlap:
            scored.append((overlap, r["id"], dict(r)))
    scored.sort(key=lambda x: (x[0], x[1]), reverse=True)
    return [item[2] for item in scored[:limit]]