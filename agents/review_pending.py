"""Pending evidence is separate from official observations."""


class ReviewNeeded(Exception):
    def __init__(self, reason: str, proposed_status: str | None = None,
                 quote: str | None = None, accepted_facts_json: str | None = None):
        super().__init__(reason)
        self.reason = reason
        self.proposed_status = proposed_status
        self.quote = quote
        self.accepted_facts_json = accepted_facts_json
