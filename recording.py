"""Run the office for a year and write down everything the screen needs to replay it."""

from functools import lru_cache

import pandas as pd

from model import KINDS, ApprovalOffice, OfficeScenario

DAYS = 250
RESULTS = "results-rules.csv"

# Places a request can be. The screen uses the same numbers.
EMPLOYEE, MANAGER, DIRECTOR, DONE, MISTAKE = range(5)

# name: label, lowest, highest, step, starting value
CONTROLS = {
    "requests_a_day": ("Requests a day", 3, 15, 1, 9),
    "mistake_rate": ("Requests that are mistakes", 0, 0.25, 0.01, 0.1),
    "away_chance": ("Days a manager is away", 0, 0.5, 0.05, 0.1),
    "managers": ("Managers", 1, 3, 1, 1),
    "backup_limit": ("Requests a backup can do", 0, 10, 1, 0),
    "director_limit": ("Requests the director can do", 1, 6, 1, 3),
    "auto_share": ("Requests that can get an instant yes", 0, 0.8, 0.05, 0),
    "check_later": ("Check instant yeses on quiet days", 0, 1, 1, 0),
    "earned_trust": ("Each type must earn trust first", 0, 1, 1, 0),
}
START = {name: control[4] for name, control in CONTROLS.items()}

# name: what it shows, its rule in results-rules.csv, settings that differ from START
STORIES = {
    "The problem": (
        "One manager checks everything. Every day off leaves a pile behind.",
        "Manager checks everything",
        {},
    ),
    "Instant yes": (
        "Small requests skip the line, and nobody looks at them again.",
        "Auto 25%",
        {"auto_share": 0.25},
    ),
    "Earned trust": (
        "Say yes now, check later. Each type earns its instant yes.",
        "Check later + trust",
        {"auto_share": 0.8, "check_later": 1, "earned_trust": 1},
    ),
    "Second manager": (
        "Two managers check everything. Fast and safe, but it takes another person.",
        "Second manager",
        {"managers": 2},
    ),
}


def clean_settings(given):
    """Fill in missing settings, and refuse unknown ones or ones out of range."""
    unknown = set(given) - set(CONTROLS)
    if unknown:
        raise ValueError(f"Unknown setting: {', '.join(sorted(unknown))}")
    settings = {}
    for name, (label, low, high, step, start) in CONTROLS.items():
        value = float(given.get(name, start))
        if not low - 1e-6 <= value <= high + 1e-6:
            raise ValueError(f"{label} must be between {low} and {high}.")
        settings[name] = int(value) if isinstance(step, int) else round(value, 4)
    return settings


def build_office(settings, seed):
    """Turn the screen's settings into an office."""
    settings = dict(settings)
    a_day = settings.pop("requests_a_day")
    chance = a_day / OfficeScenario.employees
    return ApprovalOffice(OfficeScenario(rng=seed, send_chance=chance, **settings))


def route(request, before, now):
    """List the places a request passes through today, starting where it was."""
    if request.decided_by == ("auto",):
        return [EMPLOYEE, DONE]
    path = [before]
    if before in (EMPLOYEE, MISTAKE):
        path.append(MANAGER)
    if request.is_large and before != DIRECTOR and now in (DIRECTOR, DONE):
        path.append(DIRECTOR)
    if now == DONE:
        path.append(DONE)
    return path


def record_year(settings, seed=42, days=DAYS):
    """Run a year in Mesa and return it as plain numbers."""
    model = build_office(clean_settings(settings), seed)
    kinds = list(KINDS)
    where, numbers = {}, {}  # by id(request), for requests that are still open
    requests, year = [], []
    finished = finished_wait = seen_decided = 0

    for _ in range(days):
        model.run_for(1)
        decided_today = model.decided[seen_decided:]
        seen_decided = len(model.decided)
        moves, waiting, waiting_days = [], 0, 0
        for place, group in (
            (DONE, decided_today),
            (DIRECTOR, model.director_pile),
            (MANAGER, model.manager_pile),
        ):
            for request in group:
                key = id(request)
                if key not in where:
                    where[key] = MISTAKE if request.is_fix else EMPLOYEE
                    numbers[key] = len(requests)
                    kind = -1 if request.is_fix else kinds.index(request.kind)
                    # Employees are the first agents created, so their ids start at 1
                    requests.append([request.sender - 1, int(request.is_large), kind])
                if where[key] != place:
                    path = route(request, where[key], place)
                    moves.append([numbers[key], *path])
                    where[key] = place
                if request.is_fix:
                    continue
                if place == DONE:
                    finished += 1
                    finished_wait += request.days_waited(model.day)
                else:
                    waiting += 1
                    waiting_days += request.days_waited(model.day)
        total = finished + waiting
        year.append(
            {
                "managersIn": [int(m.is_in) for m in model.managers],
                "managerPile": len(model.manager_pile),
                "directorPile": len(model.director_pile),
                "done": finished,
                "wait": round((finished_wait + waiting_days) / total, 3)
                if total
                else 0,
                "caught": model.caught,
                "missed": model.missed,
                "trust": [
                    [
                        round(model.record.level(kind), 3),
                        model.record.looks[kind],
                        int(model.record.is_trusted(kind)),
                    ]
                    for kind in kinds
                ],
                "moves": moves,
            }
        )
    return {"requests": requests, "days": year}


@lru_cache(maxsize=1)
def long_run_results():
    """Averages of 200 years for each story, from compare_rules.py."""
    table = pd.read_csv(RESULTS)
    normal = table[
        table.kinds_differ & (table.per_day == 9) & (table.mistake_rate == 0.1)
    ].set_index("rule")
    return {
        name: {
            "wait": round(float(normal.wait[rule]), 2),
            "missed": round(float(normal.missed[rule]), 1),
        }
        for name, (_, rule, _) in STORIES.items()
    }


def screen_setup():
    """Everything the page needs before it can draw."""
    keys = ("label", "min", "max", "step", "value")
    return {
        "days": DAYS,
        "employees": OfficeScenario.employees,
        "kinds": list(KINDS),
        "trustLine": 1 - OfficeScenario.risk_limit,
        "looksNeeded": OfficeScenario.looks_needed,
        "controls": {n: dict(zip(keys, c, strict=True)) for n, c in CONTROLS.items()},
        "stories": [
            {"name": name, "text": text, "settings": {**START, **changes}}
            | {"longRun": long_run_results()[name]}
            for name, (text, _, changes) in STORIES.items()
        ],
    }
