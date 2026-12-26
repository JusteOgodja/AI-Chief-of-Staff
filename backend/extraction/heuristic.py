"""Rule-based extraction for the historical dashboard pipeline."""
from __future__ import annotations
import re
from dataclasses import dataclass
from typing import Any

@dataclass
class ExtractedInfo:
    """Result of extraction from a single message."""

    topics: list[str]
    decisions: list[str]
    entities_mentioned: list[str]
    summary: str
    raw: dict[str, Any]


# Patterns for heuristic extraction (no LLM)
DECISION_PATTERNS = [
    r"\b(?:we\s+)?(?:have\s+)?decided\s+to\s+([^.!?]+)",
    r"\b(?:decision|approved|agreed)\s*[:\s]+([^.!?]+)",
    r"\b(?:let'?s?\s+)?(?:proceed|go\s+ahead)\s+(?:with\s+)?([^.!?]+)",
    r"\b(?:align(?:ed)?|agreed)\s+on\s+([^.!?]+)",
    r"\b(?:will|we'll)\s+([^.!?]+(?:by\s+\w+\s+\d+)?)",
]
TOPIC_FROM_SUBJECT = True  # use subject line as main topic
STOP_WORDS = {"the", "a", "an", "and", "or", "but", "in", "on", "at", "to", "for", "of", "by", "is", "we", "our", "this", "that"}


def _tokenize_for_topics(text: str) -> list[str]:
    """Simple tokenization: words of 3+ chars, not stopwords."""
    words = re.findall(r"\b[a-zA-Z0-9]{3,}\b", (text or "").lower())
    return [w for w in words if w not in STOP_WORDS]


def _extract_decisions_heuristic(body: str) -> list[str]:
    decisions = []
    for pat in DECISION_PATTERNS:
        for m in re.finditer(pat, body or "", re.IGNORECASE):
            s = m.group(1).strip()[:200]
            if s and s not in decisions:
                decisions.append(s)
    if not decisions and body:
        # Fallback: first sentence if it looks like a commitment
        first = (body or "").split(".")[0].strip()[:150]
        if first and any(k in first.lower() for k in ("will", "agree", "approve", "proceed", "align")):
            decisions.append(first)
    return decisions


def _extract_topics_heuristic(subject: str, body: str) -> list[str]:
    topics = []
    if TOPIC_FROM_SUBJECT and subject:
        # Subject often contains the topic
        subj_tokens = _tokenize_for_topics(subject)
        if subj_tokens:
            topics.append(" ".join(subj_tokens[:5]))
    # Add frequent words from body as secondary topics (simple)
    body_tokens = _tokenize_for_topics((body or "")[:2000])
    if body_tokens:
        from collections import Counter
        counts = Counter(body_tokens)
        for w, _ in counts.most_common(3):
            if w not in " ".join(topics).lower():
                topics.append(w)
    return topics[:5]


def _extract_entities_heuristic(body: str) -> list[str]:
    """Simple: email-like strings and capitalized multi-word names (very basic)."""
    entities = []
    for m in re.finditer(r"[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+", body or ""):
        e = m.group(0).lower()
        if e not in entities:
            entities.append(e)
    return entities


def extract_heuristic(subject: str, body: str, sender: str = "", receiver: str = "") -> ExtractedInfo:
    """
    Extract topics, decisions, entities using only rules and regex.
    No API key required.
    """
    subject = subject or ""
    body = body or ""
    topics = _extract_topics_heuristic(subject, body)
    decisions = _extract_decisions_heuristic(body)
    entities = _extract_entities_heuristic(body)
    if sender and sender not in entities:
        entities.append(sender)
    if receiver and receiver not in entities:
        entities.append(receiver)
    summary = (subject + ": " + (body[:200].strip() or "(no body)")).strip()[:300]
    return ExtractedInfo(
        topics=topics,
        decisions=decisions,
        entities_mentioned=entities,
        summary=summary,
        raw={"method": "heuristic"},
    )
