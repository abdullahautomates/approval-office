"""Rerun the interesting mixes with random luck that played no part in picking them."""

from experiments import KEYS, try_all

# name: managers, backup limit, automatic share, director limit
FINALISTS = {
    "Change nothing": (1, 0, 0.0, 3),
    "More director time (5)": (1, 0, 0.0, 5),
    "Backup (5)": (1, 5, 0.0, 3),
    "Backup (10)": (1, 10, 0.0, 3),
    "Second manager": (2, 0, 0.0, 3),
    "Auto 10%": (1, 0, 0.1, 3),
    "Auto 25%": (1, 0, 0.25, 3),
    "Backup (5) + auto 10%": (1, 5, 0.1, 3),
    "Backup (5) + auto 25%": (1, 5, 0.25, 3),
    "Backup (10) + auto 25%": (1, 10, 0.25, 3),
    "Second manager + director (5)": (2, 0, 0.0, 5),
    "Backup (5) + auto 25% + director (5)": (1, 5, 0.25, 5),
}

if __name__ == "__main__":
    settings = [
        dict(zip(KEYS, (per_day, *mix), strict=True))
        for per_day in (9, 12)
        for mix in FINALISTS.values()
    ]
    table = try_all(settings, range(1000, 1200))
    names = {mix: name for name, mix in FINALISTS.items()}
    table.insert(0, "mix", [names[tuple(row)] for row in table[KEYS[1:]].to_numpy()])
    table = table.drop(columns=KEYS[1:]).sort_values(["per_day", "wait"])
    table.to_csv("results-finalists.csv", index=False)
    print(table.round(3).to_string(index=False))
