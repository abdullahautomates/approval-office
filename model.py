"""The office: requests go in, and wait in piles until the right people say yes."""

from mesa import Model
from mesa.datacollection import DataCollector
from mesa.experimental.scenarios import Scenario

from agents import Backup, Director, Employee, Manager


class OfficeScenario(Scenario):
    """The settings we can change."""

    # How the office works
    employees: int = 24
    send_chance: float = 0.375  # 24 x 0.375 = 9 requests a day on average
    large_share: float = 0.2  # share of requests that need a second yes
    manager_limit: int = 10  # reviews one manager can do in a day
    away_chance: float = 0.1  # chance that a manager is away on a given day

    # Possible fixes
    managers: int = 1
    backup_limit: int = 0  # reviews a backup does when no manager is in
    auto_share: float = 0.0  # share of requests, smallest first, approved unseen
    director_limit: int = 3


class ApprovalOffice(Model):
    """One step is one workday."""

    def __init__(self, scenario=OfficeScenario):
        super().__init__(scenario=scenario)
        if self.scenario.auto_share + self.scenario.large_share > 1:
            raise ValueError("Large requests can't be approved automatically.")
        self.manager_pile = []
        self.director_pile = []
        self.approved = []
        Employee.create_agents(self, self.scenario.employees)
        self.managers = list(Manager.create_agents(self, self.scenario.managers))
        self.backup = Backup(self)
        self.director = Director(self)
        self.datacollector = DataCollector(
            model_reporters={
                "Manager pile": lambda m: len(m.manager_pile),
                "Director pile": lambda m: len(m.director_pile),
            }
        )

    def step(self):
        self.agents_by_type[Employee].shuffle_do("send_request")
        for manager in self.managers:
            manager.start_day()
        for manager in self.managers:
            manager.review()
        self.backup.review()
        self.director.review()
        self.datacollector.collect(self)

    def receive(self, request):
        """Approve a new request automatically if it's small enough, or file it."""
        if request.size < self.scenario.auto_share:
            self._approve(request, "auto")
        else:
            self.manager_pile.append(request)

    def first_review(self, reviewer, limit):
        """Small requests are finished here. Large ones move on to the director."""
        today, self.manager_pile = self.manager_pile[:limit], self.manager_pile[limit:]
        for request in today:
            if request.is_large:
                request.approved_by += (reviewer,)
                self.director_pile.append(request)
            else:
                self._approve(request, reviewer)

    def second_review(self, limit):
        """The director finishes large requests."""
        today = self.director_pile[:limit]
        self.director_pile = self.director_pile[limit:]
        for request in today:
            self._approve(request, "director")

    def _approve(self, request, reviewer):
        request.approved_by += (reviewer,)
        request.approved_on = self.day
        self.approved.append(request)

    @property
    def day(self):
        return int(self.time)

    @property
    def everything(self):
        """Every request ever sent, finished or not."""
        return self.approved + self.manager_pile + self.director_pile
