"""SQLite schema, connections and review projections."""
import sqlite3
from contextlib import closing
from pathlib import Path

SCHEMA = """
CREATE TABLE IF NOT EXISTS intake (
    filename TEXT PRIMARY KEY, state TEXT NOT NULL, detail TEXT
);
CREATE TABLE IF NOT EXISTS messages (
    message_id TEXT PRIMARY KEY, offer_id TEXT NOT NULL, body TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS evidence_metadata (
    message_id TEXT PRIMARY KEY,
    source_verified INTEGER,
    effective_at TEXT
);
CREATE TABLE IF NOT EXISTS facts (
    message_id TEXT NOT NULL, field TEXT NOT NULL, value TEXT NOT NULL, quote TEXT NOT NULL,
    PRIMARY KEY (message_id, field)
);
CREATE TABLE IF NOT EXISTS pending_interpretations (
    message_id TEXT PRIMARY KEY, scope TEXT NOT NULL, reason TEXT NOT NULL,
    proposed_status TEXT, quote TEXT
);
CREATE TABLE IF NOT EXISTS reviews (
    id INTEGER PRIMARY KEY, offer_id TEXT NOT NULL, field TEXT NOT NULL,
    previous_id TEXT NOT NULL, message_id TEXT NOT NULL,
    status TEXT NOT NULL DEFAULT 'pending_review',
    UNIQUE (previous_id, message_id, field)
);
"""


def connect(db: Path):
    db.parent.mkdir(parents=True, exist_ok=True)
    conn = sqlite3.connect(db)
    conn.executescript(SCHEMA)
    return conn


def reviews(conn):
    conn.row_factory = sqlite3.Row
    try:
        return [dict(row) for row in conn.execute("""
            SELECT r.id, r.offer_id, r.field, r.status, r.previous_id, r.message_id,
                   old.value AS previous_value, old.quote AS previous_quote,
                   new.value AS new_value, new.quote AS new_quote,
                   CASE WHEN r.field = 'release_vote'
                        THEN 'Review the official decision; a passed vote does not establish publication'
                        ELSE 'Verify the change with the supplier before updating the catalog'
                   END AS recommendation
            FROM reviews r
            JOIN facts old ON old.message_id=r.previous_id AND old.field=r.field
            JOIN facts new ON new.message_id=r.message_id AND new.field=r.field
            ORDER BY r.id
        """)]
    finally:
        conn.row_factory = None



def pending_projection(path: Path, limit: int):
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        # Older databases can be opened safely before the intake worker migrates them.
        present = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                             ("pending_interpretations",)).fetchone()
        if not present:
            return 0, []
        total = db.execute("SELECT COUNT(*) FROM pending_interpretations").fetchone()[0]
        rows = db.execute(
            "SELECT message_id, scope, reason, proposed_status, quote "
            "FROM pending_interpretations ORDER BY rowid DESC LIMIT ?", (limit,),
        ).fetchall()
    return total, rows
