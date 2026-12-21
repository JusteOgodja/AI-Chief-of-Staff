"""Shield confirmed eSIM observations from provisional or quoted supplier wording."""
from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation

from agents.release_votes import authored_text
from agents.review_pending import ReviewNeeded


CURRENCY = r"USD|EUR|GBP|CAD|AUD|JPY|CHF|MAD|US\$|C\$|A\$|€|£"
NUMBER = r"(?<![\d.,])\d+(?:[.,]\d+)?(?!\d|[.,]\d)"
VALUE = {
    "price": re.compile(rf"(?<!\w)(?:({CURRENCY})\s*({NUMBER})|({NUMBER})\s*({CURRENCY}))(?!\w)", re.I),
    "data_gb": re.compile(rf"({NUMBER})\s*(GB|gigabytes?|MB|megabytes?)\b", re.I),
    "validity_days": re.compile(rf"({NUMBER})(?:\s+|-)(days?)\b", re.I),
}
TENTATIVE = re.compile(
    r"\b(?:draft\w*|propos\w*|tentativ\w*|provisional\w*|preliminary|indicative|"
    r"subject to (?:\w+\s+){0,2}approval|pending (?:\w+\s+){0,2}approval|not yet (?:approved|confirmed)|"
    r"might|may (?:offer|change|increase|reduce|drop|become|be)|could|would|consider(?:ing)?|not final|"
    r"temporary|temporarily|limited[- ]time|flash sale|promo(?:tion|tional)?|trial|pilot|test[- ]only|one[- ]off|introductory|"
    r"weekend[- ]only|(?:through|until|for)\s+[^.!?;\n]{1,40}\s+only|for\s+(?:this\s+weekend|the next\s+\d+\s+(?:hours?|days?))|"
    r"until\s+(?!further notice\b)|if (?:approved|confirmed|accepted))\b", re.I
)
VOID = re.compile(
    r"\b(?:would not|will not (?:use|apply|adopt)|do not (?:use|apply)|ignore (?:the|any)|was never approved|was rejected|"
    r"not (?:an? )?(?:approved|confirmed) (?:change|rate)|"
    r"hypothetical|example only)\b", re.I
)
HISTORY = re.compile(
    r"\b(?:old|previous|earlier|original|prior|historical|superseded)\s+(?:price|quota|"
    r"allowance|validity|terms|offer|listing|notice|message|quote|rate)\b|"
    r"\b(?:used to|formerly|previously|last week|last month|in the past|no longer)\b", re.I
)
CONFIRMED = re.compile(
    r"\b(?:confirmed|approved|official|standard|permanent|current|effective|now|"
    r"remains|stays|continues|takes effect|updated|final)\b", re.I
)
LIFECYCLE = re.compile(r"\b(?:withdrawn|withdraw|cancelled|canceled|discontinued|delisted)\b", re.I)
HEADER = re.compile(r"(?i)^(?:re|fw|fwd|aw|sv):\s*")
PARTS = re.compile(r"(?<=[.!?;])(?:[ \t]+|\n+)|\n+|[ \t]+(?:but|however)[ \t]+", re.I)
CURRENCY_NAMES = {"€": "EUR", "£": "GBP", "US$": "USD", "C$": "CAD", "A$": "AUD"}


def values(field: str, text: str) -> list[tuple[str, tuple[int, int]]]:
    """Return canonical quantities and locations. An ambiguous dollar sign is not currency proof."""
    found = []
    if field not in VALUE:
        return found
    for match in VALUE[field].finditer(text):
        groups = match.groups()
        if field == "price":
            currency, number = (groups[0], groups[1]) if groups[0] else (groups[3], groups[2])
            unit = CURRENCY_NAMES.get(currency.upper(), currency.upper())
        else:
            number, typed = groups
            unit = "GB" if field == "data_gb" else "days"
        try:
            amount = Decimal(number.replace(",", "."))
            if field == "data_gb" and typed.lower().startswith("m"):
                amount /= Decimal(1000)
        except InvalidOperation:
            continue
        clean = format(amount.normalize(), "f")
        found.append((f"{clean} {unit}", match.span()))
    return found


def canonical(field: str, value: str) -> str | None:
    found = values(field, value)
    return found[0][0] if len(found) == 1 else None


def has_amount(clause: str) -> bool:
    return any(p.search(clause) for p in VALUE.values())


def explicit_change_target(field: str, clause: str) -> str | None:
    found = values(field, clause)
    unique = {item[0] for item in found}
    if len(unique) == 1:
        return next(iter(unique))
    if len(found) != 2:
        return None
    old, new = found
    prior = clause[:old[1][0]]
    between = clause[old[1][1]:new[1][0]]
    if re.search(r"\bfrom\s*$", prior, re.I) and re.fullmatch(r"\s+to\s+", between, re.I):
        return new[0]
    return None


ENVELOPE_HEADER = re.compile(r"^(from|to|cc|date|sent|subject):\s*(.*?)\s*$", re.I)


def esim_authored_text(body: str) -> tuple[str, str]:
    """Consume a genuine leading header block, not an in-body forwarded header."""
    lines = body.splitlines(keepends=True)
    fields = {}
    i = 0
    for line in lines:
        m = ENVELOPE_HEADER.fullmatch(line.rstrip("\r\n"))
        if not m:
            break
        name = m.group(1).lower()
        if name in fields:
            return authored_text(body)
        fields[name] = m.group(2)
        i += 1
    if "subject" in fields and "from" in fields and i < len(lines) and not lines[i].strip():
        # The first blank line terminates the envelope. Anything after it goes
        # through the same strict authored-text censor as a body-only input.
        return authored_text(f"Subject: {fields['subject']}\n\n" + "".join(lines[i + 1:]))
    return authored_text(body)

def screen(body: str) -> tuple[list[str], str | None]:
    """Identify trustworthy passages and keep a verbatim review anchor for risky text."""
    subject, current = esim_authored_text(body)
    subject = HEADER.sub("", subject)
    soft_context = bool(TENTATIVE.search(subject))
    approved, pending = [], []
    for piece in PARTS.split(current):
        piece = piece.strip()
        if not piece:
            continue
        classified = has_amount(piece)
        tentative = bool(TENTATIVE.search(piece))
        historical = bool(HISTORY.search(piece))
        rejected = bool(VOID.search(piece))
        lifecycle = bool(LIFECYCLE.search(piece))
        if tentative and not classified and not rejected:
            soft_context = True
        if lifecycle and not rejected:
            pending.append(piece)
            continue
        if historical or rejected:
            continue
        # A named draft governs lines beneath it; a clearly distinct confirmed
        # clause may still supply an authoritative observation.
        explicit = bool(CONFIRMED.search(piece))
        if classified and (tentative or (soft_context and not explicit)):
            pending.append(piece)
        elif classified:
            approved.append(piece)
    if not pending and soft_context and not approved and subject:
        anchor = next((piece.strip() for piece in PARTS.split(current)
                       if TENTATIVE.search(piece) and not VOID.search(piece)), None)
        if anchor and re.search(r"\b(?:rate|price|quota|data|validity|offer|promotion|plan)\b",
                                f"{subject} {anchor}", re.I):
            pending.append(anchor)
    return approved, pending[0][:500].strip() if pending else None


class EsimGuardedExtractor:
    """The model reads only current evidence; proposed changes never mutate facts."""

    def __init__(self, model):
        self.model = model
        self.strategy = None

    def __call__(self, body):
        passages, review_anchor = screen(body)
        self.strategy = "pending_review" if review_anchor else "filtered_extraction"
        accepted = []
        extraction_error = None
        if passages:
            try:
                parsed = json.loads(self.model("\n".join(passages)))
                proposed = parsed["facts"]
                if not isinstance(proposed, list) or len(proposed) > 3:
                    raise ValueError("Invalid response shape")
                seen = set()
                for fact in proposed:
                    field, value, quote = fact.get("field"), fact.get("value"), fact.get("quote")
                    if field not in VALUE or field in seen or not isinstance(value, str):
                        continue
                    if not isinstance(quote, str) or not quote.strip():
                        continue
                    candidates = [p for p in passages if quote in p]
                    standardized = canonical(field, value)
                    supporting = next((p for p in candidates
                                       if standardized and len(p) <= 500
                                       and explicit_change_target(field, p) == standardized), None)
                    if supporting:
                        accepted.append({"field": field, "value": standardized, "quote": supporting})
                        seen.add(field)
            except Exception as exc:
                extraction_error = exc
        response = json.dumps({"facts": accepted}, ensure_ascii=False)
        if review_anchor:
            raise ReviewNeeded("Provisional, temporary or lifecycle wording; do not update from this passage",
                               proposed_status=None, quote=review_anchor, accepted_facts_json=response)
        if extraction_error:
            raise extraction_error
        return response
