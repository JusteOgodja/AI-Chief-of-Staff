"""Read-only projection for the optional local, non-sensitive review queue."""
import os
import sqlite3
from contextlib import closing
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from pydantic import BaseModel


router = APIRouter()


class PendingItem(BaseModel):
    message_id: str
    scope: str
    reason: str
    proposed_status: str | None
    quote: str | None


class ReviewQueue(BaseModel):
    enabled: bool
    items: list[PendingItem]
    total: int


@router.get("/api/intake/review-queue", response_model=ReviewQueue)
def pending_items(limit: int = Query(30, ge=1, le=100)):
    """Expose only pending evidence. Enable for a local public/synthetic database."""
    configured = os.getenv("AI_CHIEF_PUBLIC_REVIEW_DB")
    if not configured:
        return ReviewQueue(enabled=False, items=[], total=0)
    path = Path(configured)
    if not path.is_absolute():
        raise HTTPException(503, "Review database requires an absolute local path")
    if not path.is_file():
        return ReviewQueue(enabled=True, items=[], total=0)
    try:
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
            # Older databases can be opened safely before the intake worker migrates them.
            present = db.execute("SELECT 1 FROM sqlite_master WHERE type='table' AND name=?",
                                 ("pending_interpretations",)).fetchone()
            if not present:
                return ReviewQueue(enabled=True, items=[], total=0)
            total = db.execute("SELECT COUNT(*) FROM pending_interpretations").fetchone()[0]
            rows = db.execute(
                "SELECT message_id, scope, reason, proposed_status, quote "
                "FROM pending_interpretations ORDER BY rowid DESC LIMIT ?", (limit,),
            ).fetchall()
    except (OSError, sqlite3.Error):
        raise HTTPException(503, "Review queue temporarily unavailable") from None
    items = [PendingItem(message_id=row[0], scope=row[1], reason=row[2],
                         proposed_status=row[3], quote=row[4]) for row in rows]
    return ReviewQueue(enabled=True, items=items, total=total)
