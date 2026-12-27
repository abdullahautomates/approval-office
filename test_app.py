"""Check the screen's controls and charts without opening a browser."""

import ipyvuetify as v
import ipywidgets
import pytest
import solara
from mesa.visualization.utils import force_update

import app
from model import ApprovalOffice, OfficeScenario


def office(days, **changes):
    settings = {**app.starting_settings(), **changes}
    model = ApprovalOffice(OfficeScenario(**settings))
    for _ in range(days):
        model.step()
    return model


def test_every_control_changes_a_real_setting():
    known = {*OfficeScenario._scenario_defaults, "rng"}
    assert set(app.controls) <= known


@pytest.mark.parametrize("end", ["min", "max"])
def test_every_slider_works_at_both_ends(end):
    for name, control in app.controls.items():
        if isinstance(control, app.Slider):
            office(5, **{name: getattr(control, end)})


@pytest.mark.parametrize("days", [0, 1, 60])
@pytest.mark.parametrize("trust", [True, False])
def test_every_panel_draws(days, trust):
    model = office(days, earned_trust=trust)
    assert app.results(model)["Mistakes missed"] == model.missed
    assert "about 9 requests a day" in app.settings_text(model)
    for draw in (app.piles_chart, app.trust_chart, app.mistakes_chart):
        draw(model).canvas.draw()


def test_trust_meters_agree_with_the_office():
    model = office(250)
    for kind in app.KINDS:
        status, _ = app.trust_status(model, kind)
        assert (status == "instant yes") == model.record.is_trusted(kind)
    assert app.trust_status(model, "supplies")[0] == "instant yes"
    assert app.trust_status(model, "contractors")[0] == "manager first"
    assert "0 of 20" in app.trust_status(office(0), "meals")[0]


def test_every_panel_redraws_after_a_step():
    """Do what Mesa's Step button does, and read the page."""
    _, page = solara.render(app.page, handle_error=False)

    def text():
        return [part for w in page.find(v.Html).widgets for part in w.children]

    def pictures():
        return [w.value for w in page.find(ipywidgets.Image).widgets]

    assert "Day 0" in text()
    before = pictures()
    assert len(before) == 3
    app.office.run_for(60)
    force_update()
    assert "Day 60" in text()
    assert all(old != new for old, new in zip(before, pictures(), strict=True))
    page.close()
