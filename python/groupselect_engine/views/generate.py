"""Views of the Generate tab: settings form and manual assignments."""

from groupselect import Algorithm

from groupselect_engine.context import EngineContext
from groupselect_engine.helpers import n_groups, raw_label
from groupselect_engine.model.field_mode import GSAppFieldMode
from groupselect_engine.model.settings import (
    ALGORITHM_SETTINGS,
    EDITABLE,
    PARETO_MAX,
)
from groupselect_engine.registry import views


@views.view("generate.settings")
def settings(ctx: EngineContext, _p) -> dict:
    """The settings form, including the sliders and the target setups."""
    project = ctx.project
    probs = project.settings["pareto_probs"]
    return {
        "hasData": project.has_data,
        "nParticipants": len(project.pdata) if project.has_data else 0,
        "nGroups": n_groups(project) if project.has_data else None,
        "settings": {key: project.settings[key] for key in EDITABLE},
        "algorithms": [
            {"name": a.name, "used": sorted(ALGORITHM_SETTINGS[a])}
            for a in Algorithm
        ],
        # One per Diversify field, in list order. A field that left and
        # rejoined Diversify gets its old weight back: it is never deleted.
        "sliders": [
            {
                "field_id": f,
                "name": project.column_name(f),
                "prob": float(probs.get(f, PARETO_MAX)),
            }
            for f in project.fields_usage[GSAppFieldMode.Diversify]
        ],
        "paretoMax": PARETO_MAX,
        "setupTargets": [
            {"setup_id": s.setup_id, "name": s.name} for s in project.setups
        ],
        "canRun": project.has_data,
    }


@views.view("generate.manuals")
def manuals(ctx: EngineContext, _p) -> dict:
    """Manual assignments, plus what the "Add" dialog offers."""
    project = ctx.project
    if not project.has_data:
        return {"manuals": [], "allocatables": [], "groups": []}
    return {
        "manuals": [
            {
                "participant": label,
                "text": f"{raw_label(project, label)}: Group {group + 1}",
                "group": group,
            }
            for label, group in project.manuals.items()
        ],
        "allocatables": [
            {"participant": label, "label": raw_label(project, label)}
            for label in project.pdata.index
            if label not in project.manuals
        ],
        "groups": [
            {"group": g, "label": f"Group {g + 1}"}
            for g in range(n_groups(project))
        ],
    }
