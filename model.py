"""The office: requests go in, and wait in piles until the right people answer."""

from mesa import Model
from mesa.datacollection import DataCollector
from mesa.experimental.scenarios import Scenario

from agents import Backup, Director, Employee, Manager, Request
from trust import TrackRecord

# How often each kind of request is a mistake, compared with the average kind.
# These numbers are made up. They average 1.
KINDS = {
    "supplies": 0.1,
    "meals": 0.2,
    "parking": 0.3,
    "books": 0.5,
    "training": 0.7,
    "software": 1.0,
    "equipment": 1.7,
    "contractors": 3.5,
}


class OfficeScenario(Scenario):
    """The settings we can change."""

    # How the office works
    employees: int = 24
    send_chance: float = 0.375  # 24 x 0.375 = 9 requests a day on average
    large_share: float = 0.2  # share of requests that need a second answer
    manager_limit: int = 10  # reviews one manager can do in a day
    away_chance: float = 0.1  # chance that a manager is away on a given day

    # Mistakes
    mistake_rate: float = 0.02  # share of requests that should get a no
    kinds_differ: bool = True  # False makes every kind equally risky
    days_to_catch: int = 10  # after this, a mistake has done its damage
    fixes_if_caught: int = 1  # new requests when a check finds it in time
    fixes_if_missed: int = 2  # new requests when nobody does

    # Possible fixes: more people
    managers: int = 1
    backup_limit: int = 0  # reviews a backup does when no manager is in
    director_limit: int = 3

    # Possible fixes: an instant yes
    auto_share: float = 0.0  # share of requests, smallest first, that can get one
    spot_check_share: float = 0.0  # share of those sent to the manager's pile anyway
    check_later: bool = False  # use quiet time to check them afterwards
    earned_trust: bool = False  # only kinds with a good record can get one
    looks_needed: int = 20
    risk_limit: float = 0.1


class ApprovalOffice(Model):
    """One step is one workday."""

    def __init__(self, scenario=OfficeScenario):
        super().__init__(scenario=scenario)
        settings = self.scenario
        # A slider can return 0.80000001, so allow a hair more than 1
        if settings.auto_share + settings.large_share > 1 + 1e-6:
            raise ValueError("Large requests can't get an instant yes.")
        if settings.mistake_rate * max(KINDS.values()) > 1:
            raise ValueError("mistake_rate is too high for the riskiest kind.")

        # Mistakes and spot checks have their own luck, so that two rules tried with
        # the same seed face exactly the same requests and days off.
        self.mistake_luck, self.spot_check_luck = self.rng.spawn(2)
        self.record = TrackRecord(settings.looks_needed, settings.risk_limit)

        self.manager_pile = []
        self.director_pile = []
        self.unchecked = []  # had an instant yes, and can still be checked in time
        self.decided = []
        self.caught = 0  # mistakes found by a check, in time
        self.missed = 0  # mistakes that did their damage
        self.never_checked = 0  # instant yeses that nobody looked at in time

        Employee.create_agents(self, settings.employees)
        self.managers = list(Manager.create_agents(self, settings.managers))
        self.backup = Backup(self)
        self.director = Director(self)
        self.datacollector = DataCollector(
            model_reporters={
                "Manager pile": lambda m: len(m.manager_pile),
                "Director pile": lambda m: len(m.director_pile),
                "Caught mistakes": "caught",
                "Missed mistakes": "missed",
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
        self.close_old_checks()
        self.datacollector.collect(self)

    def draw_kind(self):
        """Pick what a new request is about, and whether it's a mistake."""
        kind = list(KINDS)[self.mistake_luck.integers(len(KINDS))]
        risk = self.scenario.mistake_rate
        if self.scenario.kinds_differ:
            risk *= KINDS[kind]
        return kind, bool(self.mistake_luck.random() < risk)

    def receive(self, request):
        """Give a new request an instant yes if the rules allow it, or file it."""
        settings = self.scenario
        instant = request.size < settings.auto_share and (
            not settings.earned_trust or self.record.is_trusted(request.kind)
        )
        if not instant:
            self.manager_pile.append(request)
            return
        self._decide(request, "auto")
        self.unchecked.append(request)
        if self.spot_check_luck.random() < settings.spot_check_share:
            self.manager_pile.append(request)

    def work_day(self, reviewer, limit):
        """Work through the pile, then check instant yeses with any time left."""
        todays_work = self.manager_pile[:limit]
        self.manager_pile = self.manager_pile[limit:]
        for request in todays_work:
            if "auto" in request.decided_by:
                self._check(request)
            elif not request.is_fix:
                self._first_answer(request, reviewer)
            else:
                self._decide(request, reviewer)
        if self.scenario.check_later:
            self._check_with_spare_time(limit - len(todays_work))

    def _first_answer(self, request, reviewer):
        """Small requests are finished here. Large ones move on to the director."""
        self.record.add(request)
        if request.is_large:
            request.decided_by += (reviewer,)
            self.director_pile.append(request)
        else:
            self._decide(request, reviewer)

    def _check_with_spare_time(self, spare):
        """Oldest first, or riskiest kinds first if the office keeps a record."""
        if self.scenario.earned_trust:
            self.unchecked.sort(key=lambda r: self.record.risk(r.kind), reverse=True)
        for request in self.unchecked[:spare]:
            self._check(request)

    def _check(self, request):
        """Look at an instant yes. Too late, and the look finds nothing useful."""
        if request.check_closed:
            return
        request.check_closed = True
        self.unchecked = [r for r in self.unchecked if r is not request]
        self.record.add(request)
        if request.is_mistake:
            self.caught += 1
            self._add_fixes(self.scenario.fixes_if_caught)

    def close_old_checks(self):
        """Give up on instant yeses that are too old for a check to help."""
        last_day = self.day - self.scenario.days_to_catch
        for request in [r for r in self.unchecked if r.sent_on <= last_day]:
            request.check_closed = True
            self.never_checked += 1
            if request.is_mistake:
                self.missed += 1
                self._add_fixes(self.scenario.fixes_if_missed)
        self.unchecked = [r for r in self.unchecked if not r.check_closed]

    def _add_fixes(self, how_many):
        for _ in range(how_many):
            self.manager_pile.append(Request(self.day, size=0, is_fix=True))

    def second_review(self, limit):
        """The director finishes large requests."""
        today = self.director_pile[:limit]
        self.director_pile = self.director_pile[limit:]
        for request in today:
            self._decide(request, "director")

    def _decide(self, request, reviewer):
        request.decided_by += (reviewer,)
        request.decided_on = self.day
        self.decided.append(request)

    @property
    def day(self):
        return int(self.time)

    @property
    def average_wait(self):
        """Average days waited. Requests still waiting count with their wait so far."""
        waits = [r.days_waited(self.day) for r in self.everything]
        return sum(waits) / len(waits) if waits else 0.0

    @property
    def everything(self):
        """Every request employees ever sent, answered or not. Leaves out fixes."""
        waiting = [r for r in self.manager_pile if r.decided_on is None]
        everything = self.decided + waiting + self.director_pile
        return [r for r in everything if not r.is_fix]
