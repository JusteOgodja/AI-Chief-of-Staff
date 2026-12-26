"""Read-only projection for the optional local, non-sensitive review queue."""
import os
import sqlite3
from pathlib import Path

from fastapi import APIRouter, HTTPException, Query
from backend.api.contracts import PendingItem, ReviewQueue
from backend.storage.intake import pending_projection


router = APIRouter()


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
        total, rows = pending_projection(path, limit)
    except (OSError, sqlite3.Error):
        raise HTTPException(503, "Review queue temporarily unavailable") from None
    items = [PendingItem(message_id=row[0], scope=row[1], reason=row[2],
                         proposed_status=row[3], quote=row[4]) for row in rows]
    return ReviewQueue(enabled=True, items=items, total=total)
