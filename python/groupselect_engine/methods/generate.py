"""Generate tab: settings, diversity weights, manual assignments."""

from dataclasses import dataclass, field
from typing import Any

from base_app.errors import NotFoundError, UserError, ValidationError
from groupselect_engine.context import EngineContext
from groupselect_engine.helpers import n_groups, require_column
from groupselect_engine.model.settings import (
    EDITABLE,
    validate_pareto,
    validate_setting,
)
from groupselect_engine.registry import RESULT_VIEWS, registry


@dataclass
class SetSettingsParams:
    """Params of ``generate.setSettings`` (applied all-or-nothing)."""

    changes: dict[str, Any] = field(default_factory=dict)
    rev: int | None = None


@dataclass
class SetParetoParams:
    """Params of ``generate.setPareto``."""

    field_id: int
    prob: float
    rev: int | None = None


@dataclass
class AddManualParams:
    """Params of ``generate.addManual`` (`participant` is the row number)."""

    participant: int
    group: int
    rev: int | None = None


@dataclass
class RemoveManualParams:
    """Params of ``generate.removeManual``."""

    participant: int
    rev: int | None = None


@registry.method(
    "generate.setSettings",
    params=SetSettingsParams,
    mutating=True,
    invalidates=("generate.settings", "generate.manuals", "results.summary"),
)
def set_settings(ctx: EngineContext, p: SetSettingsParams) -> dict:
    """Change allocation settings; nothing is applied if any is invalid."""
    project = ctx.project
    errors = []
    validated = {}
    for key, value in p.changes.items():
        if key not in EDITABLE:
            errors.append({"field": key, "message": "unknown setting"})
            continue
        try:
            validated[key] = validate_setting(key, value)
        except ValidationError as ex:
            errors.extend(ex.data["errors"])
    if errors:
        raise ValidationError("Invalid settings.", {"errors": errors})
    project.settings.update(validated)
    return {"changed": sorted(validated)}


@registry.method(
    "generate.setPareto",
    params=SetParetoParams,
    mutating=True,
    invalidates=("generate.settings", "fields.usage"),
)
def set_pareto(ctx: EngineContext, p: SetParetoParams) -> dict:
    """Set a field's diversity weight (kept even while not Diversify)."""
    project = ctx.project
    require_column(project, p.field_id)
    project.settings["pareto_probs"][p.field_id] = validate_pareto(
        "prob", p.prob
    )
    return {"field_id": p.field_id}


@registry.method(
    "generate.addManual",
    params=AddManualParams,
    mutating=True,
    invalidates=("generate.manuals",),
)
def add_manual(ctx: EngineContext, p: AddManualParams) -> dict:
    """Pre-assign a participant (by row number) to a group (0-based)."""
    project = ctx.project
    pdata = project.require_data()
    if p.participant not in pdata.index:
        raise NotFoundError(f"There is no participant {p.participant}.")
    if p.participant in project.manuals:
        raise UserError("That participant is already assigned manually.")
    if not 0 <= p.group < n_groups(project):
        raise ValidationError(
            "That group does not exist for the current group size.",
            {"errors": [{"field": "group", "message": "out of range"}]},
        )
    project.manuals[p.participant] = p.group
    return {"participant": p.participant}


@registry.method(
    "generate.removeManual",
    params=RemoveManualParams,
    mutating=True,
    invalidates=("generate.manuals",),
)
def remove_manual(ctx: EngineContext, p: RemoveManualParams) -> dict:
    """Remove a manual assignment."""
    project = ctx.project
    if p.participant not in project.manuals:
        raise NotFoundError("That participant has no manual assignment.")
    del project.manuals[p.participant]
    return {"participant": p.participant}


__all__ = ["RESULT_VIEWS"]
