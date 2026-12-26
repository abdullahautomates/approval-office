"""The people in the office, and the requests they pass around."""

from dataclasses import dataclass

from mesa import Agent


@dataclass
class Request:
    """One thing that needs a yes. It has no rules of its own, so it isn't an agent."""

    sent_on: int
    size: float  # 0 is the smallest possible request, 1 is the largest
    is_large: bool
    approved_on: int | None = None
    approved_by: tuple = ()

    def days_waited(self, today):
        """Days from sending to final approval, or until today if still waiting."""
        end = today if self.approved_on is None else self.approved_on
        return end - self.sent_on


class Employee(Agent):
    """Each day, may send one request."""

    def send_request(self):
        settings = self.model.scenario
        if self.random.random() < settings.send_chance:
            size = self.random.random()
            is_large = size >= 1 - settings.large_share
            self.model.receive(Request(self.model.day, size, is_large))


class Manager(Agent):
    """Gives the first yes, oldest request first. Some days, is away."""

    is_in = True

    def start_day(self):
        self.is_in = self.model.rng.random() >= self.model.scenario.away_chance

    def review(self):
        if self.is_in:
            self.model.first_review("manager", self.model.scenario.manager_limit)


class Backup(Agent):
    """Gives the first yes, but only on days when no manager is in."""

    def review(self):
        if not any(manager.is_in for manager in self.model.managers):
            self.model.first_review("backup", self.model.scenario.backup_limit)


class Director(Agent):
    """Gives the second yes that large requests need."""

    def review(self):
        self.model.second_review(self.model.scenario.director_limit)
