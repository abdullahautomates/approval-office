"""How the office decides which kinds of request have earned an instant yes."""

from collections import Counter


class TrackRecord:
    """Counts what people found when they looked at each kind of request.

    A kind starts with no trust. It earns an instant yes after enough looks with few
    mistakes, and loses it again if its record gets worse.
    """

    def __init__(self, looks_needed, risk_limit):
        self.looks_needed = looks_needed
        self.risk_limit = risk_limit
        self.looks = Counter()
        self.mistakes = Counter()

    def add(self, request):
        """Remember what a person found."""
        self.looks[request.kind] += 1
        self.mistakes[request.kind] += request.is_mistake

    def risk(self, kind):
        """Estimated share of mistakes.

        Starts as if we had already seen 1 mistake in 20, so a few lucky or unlucky
        requests can't swing it too far.
        """
        return (self.mistakes[kind] + 1) / (self.looks[kind] + 20)

    def is_trusted(self, kind):
        return (
            self.looks[kind] >= self.looks_needed and self.risk(kind) < self.risk_limit
        )
