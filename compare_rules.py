"""Compare ways of giving an instant yes, once mistakes have a cost."""

import os
from multiprocessing import Pool

import numpy as np
import pandas as pd

from model import ApprovalOffice, OfficeScenario

DAYS, SEEDS = 250, range(20_000, 20_200)
LATER = {"auto_share": 0.8, "check_later": True}
RULES = {
    "Manager checks everything": {},
    "Auto 25%": {"auto_share": 0.25},
    "Auto 25% + spot checks": {"auto_share": 0.25, "spot_check_share": 0.1},
    "Check later": LATER,
    "Check later + trust": {**LATER, "earned_trust": True},
    "Backup + auto 25%": {"backup_limit": 5, "auto_share": 0.25},
    "Backup + check later + trust": {**LATER, "backup_limit": 5, "earned_trust": True},
    "Second manager": {"managers": 2},
}
KEYS = ["kinds_differ", "per_day", "mistake_rate", "rule"]


def one_year(job):
    kinds_differ, per_day, mistake_rate, rule, seed = job
    model = ApprovalOffice(
        OfficeScenario(
            rng=seed,
            send_chance=per_day / 24,
            mistake_rate=mistake_rate,
            kinds_differ=kinds_differ,
            **RULES[rule],
        )
    )
    for _ in range(DAYS):
        model.run_for(1)
    waits = np.array([r.days_waited(model.day) for r in model.everything])
    return {
        **dict(zip(KEYS, job, strict=False)),
        "wait": waits.mean(),
        "missed": model.missed,
        "caught": model.caught,
        "never_checked": model.never_checked,
    }


if __name__ == "__main__":
    offices = [(True, d, q, r) for d in (9, 12) for q in (0.02, 0.1) for r in RULES]
    # The unkind test: does trust still help when no kind is safer than another?
    offices += [
        (False, d, 0.1, r)
        for d in (9, 12)
        for r in ("Check later", "Check later + trust")
    ]
    jobs = [(*office, seed) for office in offices for seed in SEEDS]
    with Pool(max(1, os.cpu_count() - 2)) as pool:
        runs = pd.DataFrame(pool.map(one_year, jobs, chunksize=20))
    grouped = runs.groupby(KEYS, sort=False)
    table = grouped.mean()
    table["wait_error"] = grouped["wait"].sem()
    table["missed_error"] = grouped["missed"].sem()
    table = table.reset_index()
    table.to_csv("results-rules.csv", index=False)
    print(table.round(2).to_string(index=False))
