"""The people in the office, and the requests they pass around."""

from dataclasses import dataclass

from mesa import Agent


@dataclass
class Request:
    """One thing that needs a yes. It has no rules of its own, so it isn't an agent."""

    sent_on: int
    size: float  # 0 is the smallest possible request, 1 is the largest
    is_large: bool = False
    kind: str = ""  # what it's about, such as travel or software
    is_mistake: bool = False  # should get a no; only a person looking can tell
    is_fix: bool = False  # extra work caused by a mistake, not sent by an employee
    decided_on: int | None = None
    decided_by: tuple = ()
    sender: int = -1  # which employee sent it, only used to draw it
    check_closed: bool = False  # an instant yes that was checked, or ran out of time

    def days_waited(self, today):
        """Days from sending to the final answer, or until today if still waiting."""
        end = today if self.decided_on is None else self.decided_on
        return end - self.sent_on


class Employee(Agent):
    """Each day, may send one request."""

    def send_request(self):
        settings = self.model.scenario
        if self.random.random() < settings.send_chance:
            size = self.random.random()
            is_large = size >= 1 - settings.large_share
            kind, is_mistake = self.model.draw_kind()
            self.model.receive(
                Request(
                    self.model.day,
                    size,
                    is_large,
                    kind,
                    is_mistake,
                    sender=self.unique_id,
                )
            )


class Manager(Agent):
    """Gives the first answer, oldest request first. Some days, is away."""

    is_in = True

    def start_day(self):
        self.is_in = self.model.rng.random() >= self.model.scenario.away_chance

    def review(self):
        if self.is_in:
            self.model.work_day("manager", self.model.scenario.manager_limit)


class Backup(Agent):
    """Does the manager's work, but only on days when no manager is in."""

    def review(self):
        if not any(manager.is_in for manager in self.model.managers):
            self.model.work_day("backup", self.model.scenario.backup_limit)


class Director(Agent):
    """Gives the second answer that large requests need."""

    def review(self):
        self.model.second_review(self.model.scenario.director_limit)
