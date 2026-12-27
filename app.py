"""The screen: change the settings and watch the office. Start it with: solara run app.py"""

import solara
from matplotlib.figure import Figure
from matplotlib.ticker import MaxNLocator, PercentFormatter
from mesa.visualization import Slider, SolaraViz
from mesa.visualization.utils import update_counter

from model import KINDS, ApprovalOffice, OfficeScenario

BLUE, ORANGE, GREEN, GREY = "#0072B2", "#D55E00", "#00805E", "#767676"

controls = {
    "auto_share": Slider("Instant yes share", 0.8, 0, 0.8, 0.05),
    "check_later": {
        "type": "Checkbox",
        "value": True,
        "label": "Check instant yeses on quiet days",
    },
    "earned_trust": {
        "type": "Checkbox",
        "value": True,
        "label": "Each type must earn trust first",
    },
    "managers": Slider("Managers", 1, 1, 3, 1),
    "backup_limit": Slider("Backup speed", 0, 0, 10, 1),
    "director_limit": Slider("Director speed", 3, 1, 6, 1),
    "send_chance": Slider("Busyness", 0.375, 0.125, 0.625, 0.125),
    "away_chance": Slider("Days away", 0.1, 0.0, 0.5, 0.05),
    "mistake_rate": Slider("Mistake rate", 0.1, 0.0, 0.25, 0.01),
    "rng": {"type": "InputText", "value": 42, "label": "Random seed"},
}


def starting_settings():
    """Read the starting values from the controls, so the two can't disagree."""
    return {
        name: control.value if isinstance(control, Slider) else control["value"]
        for name, control in controls.items()
    }


def results(model):
    return {
        "Average wait": f"{model.average_wait:.2f} days",
        "Waiting for a manager": len(model.manager_pile),
        "Waiting for the director": len(model.director_pile),
        "Mistakes caught in time": model.caught,
        "Mistakes missed": model.missed,
    }


def settings_text(model):
    """Say what this run uses, because sliders only show a value while you use them."""
    s = model.scenario
    people = "1 manager" if s.managers == 1 else f"{s.managers} managers"
    if s.auto_share > 0:
        instant = f"The smallest {s.auto_share:.0%} can get an instant yes."
    else:
        instant = "Nothing gets an instant yes."
    return (
        f"This run: about {s.employees * s.send_chance:.0f} requests a day, "
        f"{s.mistake_rate:.0%} are mistakes. {people}, each away {s.away_chance:.0%} "
        f"of days. When none are in, a backup does {s.backup_limit} a day. "
        f"The director does {s.director_limit} a day. {instant}"
    )


def new_chart(title):
    figure = Figure(figsize=(6.4, 4.2), layout="constrained")
    axes = figure.subplots()
    axes.set_title(title, loc="left", fontweight="bold")
    axes.spines[["top", "right"]].set_visible(False)
    return figure, axes


def line_chart(model, title, colors):
    """Draw collected numbers by day."""
    figure, axes = new_chart(title)
    data = model.datacollector.get_model_vars_dataframe()
    days = range(1, len(data) + 1)
    for name, (color, style) in colors.items():
        axes.plot(days, data[name], label=name, color=color, linestyle=style)
    axes.set_xlabel("Workday")
    axes.set_xlim(left=0, right=max(10, len(data)))
    axes.set_ylim(
        bottom=0, top=max(5, data[list(colors)].max().max() * 1.35 if len(data) else 5)
    )
    axes.xaxis.set_major_locator(MaxNLocator(integer=True))
    axes.yaxis.set_major_locator(MaxNLocator(integer=True))
    axes.legend(loc="upper left", frameon=False)
    return figure


def trust_status(model, kind):
    """Say where a type stands, and pick its color."""
    record = model.record
    if record.is_trusted(kind):
        return "instant yes", GREEN
    if record.looks[kind] < record.looks_needed:
        return f"{record.looks[kind]} of {record.looks_needed} looks", GREY
    return "manager first", ORANGE


def trust_chart(model):
    """One trust meter for each type of request."""
    figure, axes = new_chart("Trust meters")
    if not model.scenario.earned_trust:
        axes.axis("off")
        axes.text(0.5, 0.5, "Earned trust is switched off", ha="center", color=GREY)
        return figure
    kinds = list(KINDS)[::-1]
    line = 1 - model.record.risk_limit
    axes.axvspan(line, 1, color=GREEN, alpha=0.1, linewidth=0)
    axes.axvline(line, color=GREEN, linestyle="--")
    for row, kind in enumerate(kinds):
        status, color = trust_status(model, kind)
        axes.plot(1 - model.record.risk(kind), row, "o", color=color, markersize=10)
        axes.text(1.01, row, status, color=color, va="center")
    axes.set_yticks(range(len(kinds)), kinds)
    axes.set_xlim(0.5, 1)
    axes.set_xlabel("Estimated share that are fine (dashed line = enough for trust)")
    axes.xaxis.set_major_formatter(PercentFormatter(1))
    return figure


def piles_chart(model):
    return line_chart(
        model,
        "Requests waiting",
        {"Manager pile": (BLUE, "-"), "Director pile": (ORANGE, "--")},
    )


def mistakes_chart(model):
    return line_chart(
        model,
        "Mistakes among instant yeses",
        {"Caught mistakes": (GREEN, "-"), "Missed mistakes": (ORANGE, "--")},
    )


@solara.component
def Summary(model):
    update_counter.get()  # redraw after every step
    with solara.Column(gap="4px"):
        solara.Text(f"Day {model.day}", style={"font-size": "1.6rem"})
        for name, value in results(model).items():
            with solara.Row(justify="space-between", style={"max-width": "320px"}):
                solara.Text(name)
                solara.Text(str(value), style={"font-weight": "bold"})
        solara.Text(settings_text(model), style={"margin-top": "12px"})
        solara.Text("Moved a slider? Press Reset, then ▶.")


@solara.component
def Piles(model):
    update_counter.get()  # redraw after every step
    solara.FigureMatplotlib(piles_chart(model), format="png")


@solara.component
def Trust(model):
    update_counter.get()  # redraw after every step
    solara.FigureMatplotlib(trust_chart(model), format="png")


@solara.component
def Mistakes(model):
    update_counter.get()  # redraw after every step
    solara.FigureMatplotlib(mistakes_chart(model), format="png")


office = ApprovalOffice(OfficeScenario(**starting_settings()))
page = SolaraViz(
    office,
    components=[Summary, Piles, Trust, Mistakes],
    model_params=controls,
    name="Approval Office",
)
page  # noqa: B018
