"""Try every mix of the first four fixes, before mistakes had a cost."""

import os
import sys
from itertools import product
from multiprocessing import Pool

import numpy as np
import pandas as pd

from model import ApprovalOffice, OfficeScenario

DAYS = 250  # about one working year
FIXES = {
    "managers": [1, 2],
    "backup_limit": [0, 5, 10],
    "auto_share": [0.0, 0.1, 0.25, 0.5],
    "director_limit": [3, 4, 5],
}
KEYS = ["per_day", *FIXES]


def one_year(job):
    """Run one office for a year and measure it."""
    settings, seed = job
    fixes = {name: settings[name] for name in FIXES}
    model = ApprovalOffice(
        OfficeScenario(
            rng=seed, send_chance=settings["per_day"] / 24, mistake_rate=0.0, **fixes
        )
    )
    for _ in range(DAYS):
        model.run_for(1)
    # Requests still waiting count too, with their wait so far. Leaving them out
    # would make an overloaded office look better than it is.
    waits = np.array([r.days_waited(model.day) for r in model.everything])
    large = np.array([r.is_large for r in model.everything])
    return {
        **settings,
        "seed": seed,
        "wait": waits.mean(),
        "wait_small": waits[~large].mean(),
        "wait_large": waits[large].mean(),
        "over_5_days": (waits > 5).mean(),
        "manager_pile": len(model.manager_pile),
        "director_pile": len(model.director_pile),
    }


def summarise(runs):
    grouped = runs.groupby(KEYS)
    table = grouped.mean().drop(columns="seed")
    table["wait_error"] = grouped["wait"].sem()
    return table.reset_index()


def try_all(settings_list, seeds):
    jobs = [(settings, seed) for settings in settings_list for seed in seeds]
    with Pool(max(1, os.cpu_count() - 2)) as pool:
        return summarise(pd.DataFrame(pool.map(one_year, jobs, chunksize=20)))


if __name__ == "__main__":
    runs = int(sys.argv[1]) if len(sys.argv) > 1 else 30
    grid = [
        dict(zip(KEYS, values, strict=True))
        for values in product([6, 9, 12], *FIXES.values())
    ]
    table = try_all(grid, range(runs))
    table.to_csv("results-all-mixes.csv", index=False)
    print(f"{len(grid)} offices, {runs} years each, saved to results-all-mixes.csv")
