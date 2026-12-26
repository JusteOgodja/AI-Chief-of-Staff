"""Shield confirmed eSIM observations from provisional or quoted supplier wording."""
from __future__ import annotations

import json
import re
from decimal import Decimal, InvalidOperation

from backend.agents.release_votes import authored_text
from backend.agents.review_pending import ReviewNeeded


CURRENCY = r"USD|EUR|GBP|CAD|AUD|JPY|CHF|MAD|US\$|C\$|A\$|€|£"
NUMBER = r"(?<![\d.,])\d+(?:[.,]\d+)?(?!\d|[.,]\d)"
VALUE = {
    "price": re.compile(rf"(?<!\w)(?:({CURRENCY})\s*({NUMBER})|({NUMBER})\s*({CURRENCY}))(?!\w)", re.I),
    "data_gb": re.compile(rf"({NUMBER})\s*(GB|gigabytes?|MB|megabytes?)\b", re.I),
    "validity_days": re.compile(rf"({NUMBER})(?:\s+|-)(days?)\b", re.I),
}
TENTATIVE = re.compile(
    r"\b(?:draft\w*|propos\w*|tentativ\w*|provisional\w*|preliminary|indicative|possible|"
    r"subject to|pending (?:\w+\s+){0,3}(?:approval|sign[- ]off|authorization)|"
    r"awaiting (?:\w+[- ]\s*){0,4}(?:approval|confirmation|sign[- ]off|authori[sz]ation)|"
    r"not (?:yet )?(?:approved|confirmed|authorized)|approval has not been granted|"
    r"might|may|could|would|consider(?:ing|ed)?|sketch(?:ed|ing)?|not final|plan(?:ning|ned) to|"
    r"under review|wait for confirmation|due to announce|budget discussion|assuming|subject to|"
    r"temporary|temporarily|limited[- ]time|flash sale|promo(?:tion|tional)?|coupon|voucher|trial|pilot|"
    r"test[- ](?:only|code)|one[- ]off|introductory|weekend[- ]only|this weekend|"
    r"(?:through|until|for)\s+[^.!?;\n]{1,50}\s+only|"
    r"for\s+(?:the next\s+\d+\s+(?:hours?|days?)|next (?:week|month|quarter|year))|"
    r"until\s+(?!further notice\b)|if\b|hypothetical|alternative)\b", re.I
)
VOID = re.compile(
    r"\b(?:would not|will not (?:use|apply|adopt)|do not (?:use|apply|list)|ignore (?:the|any)|"
    r"(?:was|were|had been) (?:never approved|(?:expressly |explicitly )?rejected|declined|not adopted)|"
    r"rejected outright|not being pursued|example only)\b", re.I
)
HISTORY = re.compile(
    r"\b(?:old|previous|earlier|original|prior|historical|superseded)\s+(?:price|quota|"
    r"allowance|validity|terms|offer|listing|notice|message|quote|card|rate)\b|"
    r"\b(?:used to|formerly|previously|last week|last month|in the past|no longer|"
    r"at the time|archive[d]? (?:only|for|below))\b", re.I
)
CONFIRMED = re.compile(
    r"\b(?:confirmed|confirms|approved|official|standard|permanent|current(?:ly)?|regular|standing|"
    r"published|live|in force|effective|now|remains|stays|continues|takes effect|updated|final|"
    r"applied|activated|changed|correction)\b", re.I
)
UNRESOLVED = re.compile(
    r"\b(?:discrepanc\w*|conflicting|inconsistent|does not match|"
    r"(?:cannot|can't|could not|not yet able to|unable to)\s+(?:(?:yet|currently|independently)\s+)?(?:confirm|verify|establish|determine|reconcile)|"
    r"no one has established|no new term is authori[sz]ed|no (?:pricing )?decision has been made|"
    r"unconfirmed|not (?:authori[sz]ed|verified)|which [^\n.!?;]{1,40} (?:applies|is correct)|"
    r"(?:feed|sheet|export|checkout|distributor|billing) [^\n.!?;]{0,40}\b(?:shows|indicates|displays)\b)\b", re.I
)
LIFECYCLE = re.compile(r"\b(?:withdrawn|withdraw|cancelled|canceled|discontinued|delisted)\b", re.I)
HEADER = re.compile(r"(?i)^(?:re|fw|fwd|aw|sv):\s*")
PARTS = re.compile(r"(?<=[.!?])(?:[ \t]+|\n+)|\n+", re.I)
CLAUSES = re.compile(r"(?<=;)[ \t]+|[ \t]+(?:but|however)[ \t]+", re.I)
FIELD_CUES = {
    "price": re.compile(r"\b(?:price|rate|tariff|cost|priced|sold for|now costs)\b", re.I),
    "data_gb": re.compile(r"\b(?:allowance|quota|data|includes?|provides?|includes|offer|plan|listing|tier|with|activated|activation)\b", re.I),
    "validity_days": re.compile(r"\b(?:valid(?:ity)?|duration|service window|service period|expires|lasts|days? from)\b|"
                                r"\b(?:includes?|provides?|plan|offer)\b[^.!?;]{0,50}\bfor\s+\d", re.I),
}
NON_CATALOG_PRICE = re.compile(
    r"\b(?:partner|wholesale|affiliate|reseller|activation|commission|refund|tax|shipping|service|processing)\s+"
    r"(?:fee|commission|rebate|credit)\b|\b(?:per sale|per agent|per referral|voucher|coupon)\b", re.I
)
NON_CATALOG_DATA = re.compile(r"\b(?:usage|consum(?:ed|ption)|remaining|used up|balance|top[- ]up|bonus)\b", re.I)
LABEL_CUES = {
    "data_gb": re.compile(r"^(?:(?:data|current|standard|included|final)\s+)*(?:allowance|quota|data)\s*:", re.I),
    "validity_days": re.compile(r"^(?:(?:current|standard|service|activation|final)\s+)*(?:validity|duration|window|service window)\s*:", re.I),
    "price": re.compile(r"^(?:(?:consumer|retail|public|current|standard|regular|final|customer)\s+)*(?:price|rate|tariff)\s*:", re.I),
}
NON_CATALOG_DURATION = re.compile(r"\b(?:deadline|notice period|delivery|support response|shipping|refund|cooldown)\b", re.I)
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
    """Select the stated current amount (never the prior or explicitly negated amount)."""
    found = values(field, clause)
    unique = {item[0] for item in found}
    if len(unique) == 1:
        # A negated single amount is not positive evidence.
        prefix = clause[:found[0][1][0]]
        if re.search(r"\b(?:not|never|rather than)\s*$", prefix, re.I):
            return None
        return next(iter(unique))
    if len(found) != 2:
        return None
    old, new = found
    prior = clause[:old[1][0]]
    between = clause[old[1][1]:new[1][0]]
    if re.search(r"\bfrom\s*$", prior, re.I) and re.fullmatch(r"\s+to\s+", between, re.I):
        return new[0]
    if re.fullmatch(r"\s*[,;]?\s*(?:not|rather than|replacing|instead of)\s+", between, re.I):
        return old[0]
    return None


def relevant_field(field: str, clause: str) -> bool:
    """Recognize catalogue field context, excluding ancillary values."""
    if not FIELD_CUES[field].search(clause):
        return False
    if field == "price" and NON_CATALOG_PRICE.search(clause):
        return False
    if field == "data_gb" and NON_CATALOG_DATA.search(clause):
        return False
    if field == "validity_days" and NON_CATALOG_DURATION.search(clause):
        return False
    return True


def supported_target(field: str, clause: str) -> str | None:
    """Require both semantic context and an explicit, uniquely current quantity."""
    return explicit_change_target(field, clause) if relevant_field(field, clause) else None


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
    """Screen authored statements, using uncertainty across adjacent clauses.

    A note that disagrees with itself is not an update merely because a value
    occurs before the uncertainty sentence. Preserve distinct supported fields
    from mixed confirmed/provisional messages.
    """
    subject, current = esim_authored_text(body)
    subject = HEADER.sub("", subject)
    soft_context = bool(TENTATIVE.search(subject))
    units = []
    for sentence in PARTS.split(current):
        sentence = sentence.strip()
        if not sentence:
            continue
        for piece in CLAUSES.split(sentence):
            piece = piece.strip()
            if piece:
                units.append((piece, sentence))
    approved, pending = [], []
    disputed_fields = set()
    uncertain = []
    for piece, sentence in units:
        fields = {field for field in VALUE if values(field, piece)}
        if UNRESOLVED.search(piece):
            uncertain.append((piece, fields))
            disputed_fields |= fields
            if not fields:
                # The uncertainty might be a follow-up sentence with no amount.
                for field, cue in FIELD_CUES.items():
                    if cue.search(piece):
                        disputed_fields.add(field)
    if uncertain and not disputed_fields:
        # Unspecified conflicting views cannot be silently disambiguated.
        disputed_fields = {field for piece, _ in units for field in VALUE if values(field, piece)}
    # Prefer the explanation of the unresolved issue, not a bare conflicting amount.
    for piece, _ in uncertain:
        if not has_amount(piece):
            pending.append(piece)
    for piece, sentence in units:
        classified = has_amount(piece)
        tentative = bool(TENTATIVE.search(piece))
        historical = bool(HISTORY.search(piece))
        rejected = bool(VOID.search(piece))
        lifecycle = bool(LIFECYCLE.search(piece))
        fields = {field for field in VALUE if values(field, piece)}
        explicit = bool(CONFIRMED.search(piece))
        if lifecycle and not rejected:
            pending.append(piece)
            continue
        if historical or rejected:
            continue
        # A rejected alternative in the same sentence is not an actionable draft.
        if tentative and VOID.search(sentence) and not explicit:
            continue
        if tentative and not classified:
            soft_context = True
            if re.search(r"\b(?:price|rate|quota|allowance|validity|offer|plan|promotion)\b", piece, re.I):
                pending.append(piece)
            continue
        if classified and (tentative or UNRESOLVED.search(piece)
                           or (soft_context and not explicit)
                           or (fields & disputed_fields and not explicit)):
            pending.append(piece)
        elif classified:
            if fields & disputed_fields and not re.search(
                r"\b(?:reconcil(?:ed|iation is complete)|resolved|verified)\b", piece, re.I):
                # An apparently confirmed value also needs review if this very note
                # says the same field is unresolved, unless it explicitly resolves it.
                pending.append(piece)
            else:
                approved.append(piece)
    if not pending and soft_context and not approved and subject:
        anchor = next((piece for piece, _ in units
                       if TENTATIVE.search(piece) and not VOID.search(piece)), None)
        if anchor and re.search(r"\b(?:rate|price|quota|data|validity|offer|promotion|plan)\b",
                                f"{subject} {anchor}", re.I):
            pending.append(anchor)
    for field in VALUE:
        for piece in list(approved):
            if values(field, piece) and relevant_field(field, piece) and supported_target(field, piece) is None:
                pending.append(piece)
                approved.remove(piece)
    # If several apparently current passages give incompatible quantities, never
    # accept one based on arbitrary list order or the model's chosen quote.
    for field in VALUE:
        candidates = [(supported_target(field, piece), piece) for piece in approved]
        distinct = {value for value, _ in candidates if value is not None}
        if len(distinct) > 1:
            conflict = next(piece for value, piece in candidates if value is not None)
            pending.insert(0, conflict)
            approved = [p for p in approved if not values(field, p)]
    if pending:
        # Keep a verbatim excerpt containing the actual review cue, never a
        # synthesized statement or an anchor cut in the middle of a word.
        anchor = next((piece for piece in pending if 3 <= len(piece) <= 500), None)
    else:
        anchor = None
    return approved, anchor


class EsimGuardedExtractor:
    """AI proposals are grounded in semantic support; narrow grammar can fill omissions.

    The grammar handles direct, unambiguous catalogue assertions only. If the
    model emits a conflicting or unsupported fact, the affected field goes to
    review, not to the observation table. A provider outage remains a failure.
    """

    def __init__(self, model):
        self.model = model
        self.strategy = None

    def __call__(self, body):
        passages, review_anchor = screen(body)
        self.strategy = "pending_review" if review_anchor else "filtered_extraction"
        accepted = {}
        extraction_error = None
        rejected = set()
        grammar = {}
        subject, authored = esim_authored_text(body)
        direct_context = bool(CONFIRMED.search(authored) or
                              (CONFIRMED.search(subject) and not TENTATIVE.search(subject)))

        def independently_explicit(field, evidence):
            return bool(CONFIRMED.search(evidence) or
                        (direct_context and LABEL_CUES[field].search(evidence)))

        for field in VALUE:
            for piece in passages:
                candidate = supported_target(field, piece)
                if candidate and len(piece) <= 500:
                    grammar[field] = (candidate, piece)
        if passages:
            try:
                parsed = json.loads(self.model("\n".join(passages)))
                proposed = parsed["facts"]
                if not isinstance(proposed, list) or len(proposed) > 3:
                    raise ValueError("Invalid response shape")
                for fact in proposed:
                    if not isinstance(fact, dict):
                        raise ValueError("Invalid fact shape")
                    field, value, quote = fact.get("field"), fact.get("value"), fact.get("quote")
                    if field not in VALUE:
                        continue
                    if field in accepted or field in rejected or not isinstance(value, str):
                        rejected.add(field)
                        accepted.pop(field, None)
                        continue
                    if not isinstance(quote, str) or not quote.strip():
                        rejected.add(field)
                        continue
                    candidates = [p for p in passages if quote in p]
                    standardized = canonical(field, value)
                    supporting = next((p for p in candidates
                                       if standardized and len(p) <= 500
                                       and supported_target(field, p) == standardized), None)
                    if supporting:
                        accepted[field] = {"field": field, "value": standardized, "quote": supporting}
                    elif field in grammar and standardized == grammar[field][0] and independently_explicit(field, grammar[field][1]):
                        # The model agreed on the value but its quote may have
                        # lost punctuation or decimal formatting. A separately
                        # verified, exact authored clause supplies the citation.
                        accepted[field] = {"field": field, "value": standardized, "quote": grammar[field][1]}
                    else:
                        # Only disagreement about a supported grammar candidate
                        # requires a specific review; hallucinated fields cannot
                        # create facts. Never silently repair a contradictory value.
                        if field in grammar:
                            rejected.add(field)
                            review_anchor = review_anchor or grammar[field][1]
                # A small local model can omit simple, independently verifiable
                # values. Narrow explicit grammar, not the model's confidence,
                # may supply a unique, grounded statement it did not propose.
                for field, (value, evidence) in grammar.items():
                    if field not in accepted and field not in rejected and independently_explicit(field, evidence):
                        accepted[field] = {"field": field, "value": value, "quote": evidence}
                        self.strategy = "grounded_grammar_completion"
                for field in rejected:
                    if field in grammar:
                        review_anchor = review_anchor or grammar[field][1]
                # Any unextracted supported value that remains uncertain is
                # visible in the queue rather than silently discarded.
                for field, (_, evidence) in grammar.items():
                    if field not in accepted:
                        review_anchor = review_anchor or evidence
            except Exception as exc:
                extraction_error = exc
        response = json.dumps({"facts": list(accepted.values())}, ensure_ascii=False)
        if extraction_error:
            # Do not commit partial model output after an invalid response.
            if review_anchor:
                raise ReviewNeeded("Unresolved passage and extraction unavailable; review without updating",
                                   quote=review_anchor) from extraction_error
            raise extraction_error
        if review_anchor:
            self.strategy = "pending_review"
            raise ReviewNeeded("Provisional, conflicting, unsupported or lifecycle wording; verify before updating",
                               proposed_status=None, quote=review_anchor, accepted_facts_json=response)
        return response
