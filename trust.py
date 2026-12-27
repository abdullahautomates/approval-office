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

    def level(self, kind):
        """How full the trust meter is, from 0 to 1.

        It starts empty and fills as people look. It only passes the line at
        1 - risk_limit when the kind is trusted.
        """
        share_fine = 1 - self.risk(kind)
        if self.looks[kind] >= self.looks_needed:
            return share_fine
        filled = share_fine * self.looks[kind] / self.looks_needed
        return min(filled, 1 - self.risk_limit)

    def is_trusted(self, kind):
        return (
            self.looks[kind] >= self.looks_needed and self.risk(kind) < self.risk_limit
        )
