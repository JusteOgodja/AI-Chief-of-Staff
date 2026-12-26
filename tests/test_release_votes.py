import json

import pytest

from backend.agents.intake import parse_facts
from backend.agents.release_votes import ReleaseVoteExtractor
from backend.agents.review_pending import ReviewNeeded


def never_called(_):
    raise AssertionError("Clear archive markers and personal ballots must not call the model")


@pytest.mark.parametrize(("source", "value"), [
    ("Subject: [VOTE] Windowed release\n\nPlease vote in the next five days.", "opened"),
    ("Subject: [RESULT][VOTE] Windowed release\n\nThe vote passed with four binding votes.", "approved"),
    ("Subject: [RESULT][VOTE] Windowed release\n\nWe will publish the approved artifacts.", "approved"),
    ("Subject: [CANCEL][VOTE] Windowed release\n\nI am cancelling this vote.", "cancelled"),
    ("Subject: Re: [VOTE] Windowed release\n\n-1 (binding)\n\n> Please vote in the next five days.", None),
    ("Subject: Re: Windowed release\n\nIf the vote passed, the files will be ready.", None),
    ("Subject: Re: [VOTE] Windowed release\n\nThanks!\n\nOn Tue, Test Owner wrote:\nThe vote passed.", None),
    ("Subject: [ANNOUNCE] Release available\n\nThe new binaries have been published.", None),
])
def test_vote_profile_only_accepts_authored_decisions(source, value):
    extract = ReleaseVoteExtractor(never_called)
    facts = parse_facts(extract, source, ("release_vote",))
    assert ([f.value for f in facts] or [None]) == [value]


def test_model_is_used_to_verify_authored_evidence_without_formal_tags():
    evidence = "The vote was cancelled after feedback."
    seen = []

    def model(text):
        seen.append(text)
        return json.dumps({"facts": [{"field": "release_vote", "value": "cancelled",
                                     "quote": "vote was cancelled"}]})

    extract = ReleaseVoteExtractor(model)
    with pytest.raises(ReviewNeeded) as pending:
        parse_facts(extract, "Subject: Re: Release\n\n" + evidence + "\n> Old message.",
                    ("release_vote",))
    assert pending.value.proposed_status == "cancelled"
    assert pending.value.quote == "vote was cancelled"
    assert len(seen) == 1 and "Old message" not in seen[0]
    assert extract.strategy == "pending_review"


def test_model_cannot_promote_unsupported_vote():
    output = '{"facts":[{"field":"release_vote","value":"approved","quote":"vote was cancelled"}]}'
    extract = ReleaseVoteExtractor(lambda _: output)
    with pytest.raises(ReviewNeeded) as pending:
        parse_facts(extract, "The vote was cancelled after feedback.", ("release_vote",))
    assert pending.value.proposed_status == None
    assert pending.value.quote == None
