"""Check the office against answers we can work out without a simulation."""

from math import comb

import numpy as np
import pytest

from model import ApprovalOffice, OfficeScenario

PLAIN = {"large_share": 0.0, "away_chance": 0.0}  # the first version's rules


def run(days, rng=1, **settings):
    model = ApprovalOffice(OfficeScenario(rng=rng, **settings))
    for _ in range(days):
        model.run_for(1)
    return model


def piles(model, name="Manager pile"):
    return model.datacollector.get_model_vars_dataframe()[name]


def test_pile_grows_by_two_a_day():
    """12 arrive, 10 are handled, so 2 more are left over each day."""
    model = run(20, employees=12, send_chance=1.0, **PLAIN)
    assert piles(model).tolist() == [2 * day for day in range(1, 21)]


def test_waits_match_the_place_in_line():
    """Request n is sent on day n // 12 + 1 and approved on day n // 10 + 1."""
    model = run(20, employees=12, send_chance=1.0, **PLAIN)
    waits = [r.days_waited(model.day) for r in model.decided]
    assert waits == [n // 10 - n // 12 for n in range(200)]


def test_second_manager_doubles_the_limit():
    model = run(20, employees=24, send_chance=1.0, managers=2, **PLAIN)
    assert piles(model).tolist() == [4 * day for day in range(1, 21)]


def test_director_pile_grows_when_everything_is_large():
    """8 large requests a day, 3 second reviews, so 5 more are left over each day."""
    model = run(20, employees=8, send_chance=1.0, large_share=1.0, away_chance=0.0)
    assert piles(model).tolist() == [0] * 20
    assert piles(model, "Director pile").tolist() == [5 * d for d in range(1, 21)]


def test_backup_only_works_when_no_manager_is_in():
    always_away = {"send_chance": 1.0, "large_share": 0.0, "away_chance": 1.0}
    assert len(run(10, **always_away).decided) == 0
    assert len(run(10, backup_limit=5, **always_away).decided) == 50
    never_away = run(10, send_chance=1.0, backup_limit=5, **PLAIN)
    assert len(never_away.decided) == 100


def test_right_people_approve_each_request():
    model = run(500, backup_limit=5, auto_share=0.25)
    routes = {(r.is_large, r.decided_by) for r in model.decided}
    assert routes == {
        (False, ("auto",)),
        (False, ("manager",)),
        (False, ("backup",)),
        (True, ("manager", "director")),
        (True, ("backup", "director")),
    }
    sent = [r for r in model.decided if not r.is_fix]
    assert all((r.decided_by == ("auto",)) == (r.size < 0.25) for r in sent)


def test_large_requests_cannot_be_automatic():
    with pytest.raises(ValueError, match="Large"):
        run(1, large_share=0.2, auto_share=0.9)


def test_no_request_is_lost_or_approved_early():
    model = run(500, send_chance=0.5)
    ids = {id(r) for r in model.everything}
    assert len(ids) == len(model.everything)
    # 24 employees x 0.5 x 500 days = 6000 expected; 5 standard deviations is 274
    assert len(ids) == pytest.approx(6000, abs=274)
    assert all(r.days_waited(model.day) >= 0 for r in model.everything)


def test_same_seed_gives_same_run():
    a, b, c = (piles(run(100, rng=seed)) for seed in (7, 7, 8))
    assert a.equals(b)
    assert not a.equals(c)


def exact_average_pile(employees, chance, limit, away, size=400):
    """Average manager pile in the long run, from probabilities alone."""
    move = np.zeros((size, size))
    for pile in range(size):
        for k in range(employees + 1):
            sent = comb(employees, k) * chance**k * (1 - chance) ** (employees - k)
            for capacity, odds in ((limit, 1 - away), (0, away)):
                left = min(max(pile + k - capacity, 0), size - 1)
                move[pile, left] += sent * odds
    odds = np.zeros(size)
    odds[0] = 1
    for _ in range(3000):
        odds = odds @ move
    return odds @ np.arange(size)


@pytest.mark.parametrize(("chance", "away"), [(0.375, 0.0), (0.25, 0.1)])
def test_random_office_matches_probability_theory(chance, away):
    exact = exact_average_pile(24, chance, 10, away)
    averages = [
        piles(run(1000, rng=seed, send_chance=chance, away_chance=away))[100:].mean()
        for seed in range(20)
    ]
    error = np.std(averages, ddof=1) / np.sqrt(len(averages))
    print(f"\nexact {exact:.3f}, simulated {np.mean(averages):.3f} +/- {error:.3f}")
    assert np.mean(averages) == pytest.approx(exact, abs=4 * error)
