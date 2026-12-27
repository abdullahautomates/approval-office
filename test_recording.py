"""Check that the recording the screen plays back is what the office really did."""

import json
import threading
import time
import urllib.error
import urllib.request
from collections import Counter

import pytest
import uvicorn

import recording as rec
from server import app

ALL = [settings for _, _, settings in rec.STORIES.values()]


@pytest.mark.parametrize("settings", ALL)
def test_recording_matches_the_model(settings):
    year = rec.record_year(settings, seed=3, days=120)
    model = rec.build_office(rec.clean_settings(settings), 3)
    for day in year["days"]:
        model.run_for(1)
        assert day["managerPile"] == len(model.manager_pile)
        assert day["directorPile"] == len(model.director_pile)
        assert day["wait"] == pytest.approx(model.average_wait, abs=0.001)
        assert (day["caught"], day["missed"]) == (model.caught, model.missed)


@pytest.mark.parametrize("settings", ALL)
def test_replaying_the_moves_gives_the_same_piles(settings):
    """Follow every move by hand, the way the screen does."""
    year = rec.record_year({**settings, "requests_a_day": 12}, seed=5)
    place = {}
    for day in year["days"]:
        for number, *path in day["moves"]:
            sender, large, kind = year["requests"][number]
            start = rec.MISTAKE if kind == -1 else rec.EMPLOYEE
            assert path[0] == place.get(number, start)
            assert path == sorted(path) or path[0] == rec.MISTAKE
            assert (rec.DIRECTOR in path[1:]) <= bool(large)
            assert kind == -1 or 0 <= sender < 24
            place[number] = path[-1]
        piles = Counter(place.values())
        assert piles[rec.MANAGER] == day["managerPile"]
        assert piles[rec.DIRECTOR] == day["directorPile"]


def test_trust_meter_passes_the_line_only_when_trusted():
    year = rec.record_year(rec.STORIES["Earned trust"][2])
    line = rec.screen_setup()["trustLine"]
    states = [state for day in year["days"] for state in day["trust"]]
    assert {trusted for _, _, trusted in states} == {0, 1}
    for level, looks, trusted in states:
        if trusted:
            assert looks >= 20
            assert level >= line - 0.0005  # the recording is rounded
        else:
            assert level <= line + 0.0005


def test_bad_settings_are_refused():
    with pytest.raises(ValueError, match="between"):
        rec.clean_settings({"managers": 9})
    with pytest.raises(ValueError, match="Unknown"):
        rec.clean_settings({"nonsense": 1})


@pytest.fixture(scope="module")
def site():
    server = uvicorn.Server(uvicorn.Config(app, port=8799, log_level="error"))
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()
    while not server.started:
        time.sleep(0.05)
    yield "http://127.0.0.1:8799"
    server.should_exit = True
    thread.join(5)


def test_the_site_answers(site):
    for path in ("/", "/app.js", "/office3d.js", "/api/setup"):
        assert urllib.request.urlopen(site + path).status == 200
    reply = urllib.request.urlopen(site + "/api/year?managers=2&seed=1")
    assert json.load(reply) == rec.record_year({"managers": 2}, seed=1)


@pytest.mark.parametrize("query", ["managers=9", "managers=x", "seed=-1", "what=1"])
def test_the_site_refuses_bad_settings(site, query):
    with pytest.raises(urllib.error.HTTPError, match="400"):
        urllib.request.urlopen(f"{site}/api/year?{query}")
