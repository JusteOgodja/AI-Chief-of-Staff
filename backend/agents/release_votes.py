"""Conservative evidence rules for the public archive release-vote profile."""
import json
import re

from backend.agents.review_pending import ReviewNeeded


SUBJECT = re.compile(r"^\s*Subject:\s*([^\n]+)\n+", re.I)
HISTORY = re.compile(r"(?im)^(?:\s*>|\s*On .+wrote:\s*$|\s*-+Original Message-+|\s*From:\s|\s*De:\s)")
BALLOT = re.compile(r"(?m)^\s*(?:my vote(?: is)?\s*[:=]?\s*)?(?:[+\-−]\s*1|0)(?=\s|$|\()", re.I)
CUES = {
    "opened": re.compile(r"\b(?:call(?:ing)? (?:for )?(?:a |the )?vote|please vote (?:on|in|for|to)|vote will (?:be |stay )?open|start(?:ing)? (?:a |the )vote)\b", re.I),
    "approved": re.compile(r"\b(?:vote (?:has )?pass(?:ed|es)|vote (?:has been|was|is) approved|approved artifacts)\b", re.I),
    "cancelled": re.compile(r"\b(?:(?:i |we )(?:am |are )?cancel(?:l?ing)? (?:this|the) vote|vote (?:is|was|has been) cancel(?:l?ed)|cancel the vote for)\b", re.I),
    "rejected": re.compile(r"\b(?:vote (?:has )?failed|vote (?:was|is|has been) rejected)\b", re.I),
}


def authored_text(text):
    match = SUBJECT.match(text)
    subject = match.group(1) if match else ""
    content = text[match.end():] if match else text
    history = HISTORY.search(content)
    return subject, content[:history.start()] if history else content


def choices_for(body):
    """Only current authored evidence; a subject cannot serve as the quote."""
    subject, content = authored_text(body)
    is_reply = bool(re.match(r"^\s*(?:re|fw|fwd|aw|sv):", subject, re.I))
    headers = re.findall(r"\[([A-Z ]+)\]", subject.upper())
    if BALLOT.search(content[:220]) and (is_reply or "RESULT" not in headers):
        return {}, True
    choices = {}
    for status, regex in CUES.items():
        match = regex.search(content)
        if not match:
            continue
        # Do not treat "if the vote passed" or "don't cancel the vote" as decisions.
        before = content[max(0, match.start() - 32):match.start()]
        if re.search(r"\b(?:if|whether|might|could|should|don't|do not|not)\b[^.!?\n]*$", before, re.I):
            continue
        if status == "approved" and match.group().casefold() == "approved artifacts" and "RESULT" not in headers:
            continue
        # Keep verbatim sentence/line context, but avoid including anything quoted.
        start = content.rfind("\n", 0, match.start()) + 1
        end = content.find("\n", match.end())
        end = len(content) if end < 0 else end
        quote = content[start:end].strip()
        choices[status] = quote if len(quote) <= 500 else match.group()
    return choices, False


class ReleaseVoteExtractor:
    """Explicit formal decisions use rules; ambiguous ones need model agreement."""

    def __init__(self, model):
        self.model = model
        self.strategy = None

    def __call__(self, body):
        candidates, ballot = choices_for(body)
        subject, authored = authored_text(body)
        tags = re.findall(r"\[([A-Z ]+)\]", subject.upper())
        self.strategy = "ballot" if ballot else "no_evidence"
        status = None
        if not ballot and len(candidates) == 1:
            only = next(iter(candidates))
            if (only == "opened" and "VOTE" in tags and "RESULT" not in tags and "CANCEL" not in tags
                    and not re.match(r"^\s*(?:re|fw|fwd|aw|sv):", subject, re.I)
                    or only in ("approved", "rejected") and "RESULT" in tags
                    or only == "cancelled" and "CANCEL" in tags):
                status = only
                self.strategy = "explicit_archive_marker"
        formal = bool(set(tags) & {"VOTE", "RESULT", "CANCEL"})
        is_reply = bool(re.match(r"^\s*(?:re|fw|fwd|aw|sv):", subject, re.I))
        if not ballot and status is None and (candidates or (formal and not is_reply)):
            # Record tentative interpretations separately; never update official facts.
            self.strategy = "pending_review"
            try:
                result = json.loads(self.model(authored))
                facts = result.get("facts")
                if not isinstance(facts, list) or len(facts) != 1:
                    raise ValueError("Expected one proposed interpretation")
                fact = facts[0]
                quote = fact.get("quote")
                proposal = fact.get("value")
                if (fact.get("field") != "release_vote" or proposal not in CUES
                        or not isinstance(quote, str) or not 3 <= len(quote) <= 500
                        or quote not in authored
                        or (candidates and (proposal not in candidates or quote not in candidates[proposal]))):
                    raise ValueError("Unsupported proposal")
            except Exception:
                raise ReviewNeeded("Unclear vote wording or missing usable evidence") from None
            raise ReviewNeeded("Tentative interpretation; verify the source before accepting",
                               proposal, quote)
        return json.dumps({"facts": [
            {"field": "release_vote", "value": status, "quote": candidates[status]}
        ] if status else []}, ensure_ascii=False)
