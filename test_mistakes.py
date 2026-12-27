"""Check mistakes, later checks and earned trust against answers known in advance."""

import pytest

from agents import Request
from model import KINDS, ApprovalOffice, OfficeScenario
from trust import TrackRecord

ALL_BAD = {"send_chance": 1.0, "large_share": 0.0, "away_chance": 0.0} | {
    "mistake_rate": 1 / max(KINDS.values()),
}


def run(days, rng=1, **settings):
    model = ApprovalOffice(OfficeScenario(rng=rng, **settings))
    for _ in range(days):
        model.run_for(1)
    return model


def test_kinds_average_out_to_the_mistake_rate():
    assert sum(KINDS.values()) / len(KINDS) == pytest.approx(1)
    for differ in (True, False):
        sent = run(3000, mistake_rate=0.1, kinds_differ=differ).everything
        # About 27,000 requests; 5 standard deviations is 0.0092
        share = sum(r.is_mistake for r in sent) / len(sent)
        assert share == pytest.approx(0.1, abs=0.0092)
        risky = [r.is_mistake for r in sent if r.kind == "contractors"]
        expected = 0.35 if differ else 0.1
        assert sum(risky) / len(risky) == pytest.approx(expected, abs=0.045)


def test_missed_mistakes_become_fixes_on_time():
    """Nobody checks, so each mistake causes two fixes once 10 days have passed."""
    model = run(10, auto_share=1.0, **ALL_BAD)
    assert model.missed == 0
    model.run_for(1)
    day_one = [r for r in model.everything if r.sent_on == 1]
    assert model.never_checked == len(day_one)
    assert model.missed == sum(r.is_mistake for r in day_one) > 0
    assert len(model.manager_pile) == 2 * model.missed
    assert all(r.is_fix and r.sent_on == 11 for r in model.manager_pile)


def test_check_later_catches_everything_when_there_is_time():
    model = run(200, auto_share=1.0, check_later=True, manager_limit=100, **ALL_BAD)
    mistakes = sum(r.is_mistake for r in model.everything)
    assert model.caught == mistakes > 0
    assert model.missed == model.never_checked == 0
    fixes = [r for r in model.decided + model.manager_pile if r.is_fix]
    assert len(fixes) == mistakes


def test_checks_never_delay_waiting_requests():
    """With no mistakes, checking later must not change anybody's wait."""
    settings = {"auto_share": 0.25, "mistake_rate": 0.0, "rng": 3}
    without, with_checks = run(300, **settings), run(300, check_later=True, **settings)
    waits = [
        [r.days_waited(m.day) for r in m.everything] for m in (without, with_checks)
    ]
    assert waits[0] == waits[1]
    assert with_checks.never_checked < without.never_checked


def test_every_instant_yes_is_accounted_for():
    model = run(400, auto_share=0.8, check_later=True, mistake_rate=0.1)
    instant = [r for r in model.decided if r.decided_by == ("auto",)]
    open_ids = {id(r) for r in model.unchecked}
    assert {id(r) for r in instant if not r.check_closed} == open_ids
    closed_mistakes = sum(r.is_mistake for r in instant if r.check_closed)
    assert closed_mistakes == model.caught + model.missed
    fixes = [r for r in model.decided + model.manager_pile if r.is_fix]
    assert len(fixes) == model.caught + 2 * model.missed


def test_spot_checks_happen_at_the_chosen_rate():
    settings = {"auto_share": 0.5, "send_chance": 0.25, "mistake_rate": 0.0}
    nobody = run(2000, spot_check_share=0.0, **settings)
    some = run(2000, spot_check_share=0.1, **settings)
    # About 6,000 instant yeses; 5 standard deviations is 0.02
    skipped = some.never_checked / nobody.never_checked
    assert skipped == pytest.approx(0.9, abs=0.02)


def test_trust_is_earned_and_lost():
    record = TrackRecord(looks_needed=20, risk_limit=0.1)
    good, bad = Request(1, 0, kind="a"), Request(1, 0, kind="a", is_mistake=True)
    for _ in range(19):
        record.add(good)
    assert not record.is_trusted("a")
    record.add(good)
    assert record.is_trusted("a")
    assert not record.is_trusted("b")
    for _ in range(5):
        record.add(bad)
    assert not record.is_trusted("a")


def test_risky_kinds_rarely_get_an_instant_yes():
    model = run(
        1000, auto_share=0.8, check_later=True, earned_trust=True, mistake_rate=0.1
    )

    def instant_share(kind):
        small = [r for r in model.decided if r.kind == kind and not r.is_large]
        return sum(r.decided_by == ("auto",) for r in small) / len(small)

    assert instant_share("supplies") > 0.9
    assert instant_share("contractors") < 0.1


def test_large_requests_always_see_both_people():
    model = run(500, auto_share=0.8, check_later=True, earned_trust=True)
    routes = {r.decided_by for r in model.decided if r.is_large}
    assert routes == {("manager", "director")}


def test_rules_face_the_same_requests():
    """Same seed, different rules: identical requests, so comparisons are fair."""
    runs = [run(100, rng=5), run(100, rng=5, auto_share=0.8, earned_trust=True)]
    sent = [
        sorted((r.sent_on, r.size, r.kind, r.is_mistake) for r in m.everything)
        for m in runs
    ]
    assert sent[0] == sent[1]
