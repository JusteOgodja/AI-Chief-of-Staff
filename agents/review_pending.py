"""A pending interpretation is not an accepted fact."""


class ReviewNeeded(Exception):
    def __init__(self, reason: str, proposed_status: str | None = None, quote: str | None = None):
        super().__init__(reason)
        self.reason = reason
        self.proposed_status = proposed_status
        self.quote = quote
