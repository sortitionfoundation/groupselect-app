"""The "Generate Groups!" call: the one place groupselect is invoked."""

from dataclasses import dataclass
from typing import Any

from groupselect import Algorithm, FieldMode, allocate_pandas

from base_app.errors import UserError
from base_app.rpc.progress import ProgressSink
from groupselect_engine.compute import scores, tables
from groupselect_engine.context import EngineContext
from groupselect_engine.helpers import n_groups
from groupselect_engine.model.field_mode import (
    GSAppFieldMode,
    map_field_modes,
)
from groupselect_engine.model.settings import PARETO_MAX
from groupselect_engine.model.setup import GSSetup
from groupselect_engine.registry import RESULT_VIEWS, registry


@dataclass
class RunParams:
    """Params of ``allocation.run``.

    `setup_id` is the setup to add the new rounds to; ``None`` creates a new
    setup.
    """

    setup_id: int | None = None
    rev: int | None = None


def manuals_by_position(project) -> dict[int, int]:
    """The manual assignments keyed the way ``allocate_pandas`` wants.

    The project stores them by participant row *label* (what the user sees,
    1-based); ``allocate_pandas`` validates and uses row *positions*
    (0-based). Pinned by ``tests/golden/manuals_contract.json``; the old app
    passed labels straight through, shifting every manual by one.
    """
    position = {
        label: i for i, label in enumerate(project.pdata_mapped.index)
    }
    return {position[label]: g for label, g in project.manuals.items()}


def build_call(project) -> dict[str, Any]:
    """The keyword arguments of the ``allocate_pandas`` call."""
    algorithm = Algorithm[project.settings["algorithm"]]
    fields = {
        field_id: map_field_modes(mode)
        for mode, field_ids in project.fields_usage.items()
        for field_id in field_ids
    }
    settings = {
        key: value
        for key, value in project.settings.items()
        if key not in ("n_part_per_group", "n_allocations")
    }
    # Only diversity weights of fields that currently diversify; a field
    # without a stored weight gets the slider's default (the maximum).
    settings["pareto_probs"] = {
        field_id: float(
            project.settings["pareto_probs"].get(field_id, PARETO_MAX)
        )
        for field_id in project.fields_usage[GSAppFieldMode.Diversify]
    }
    return {
        "participants": project.pdata_mapped,
        "fields": fields,
        "n_part_per_group": project.settings["n_allocations"]
        * [project.settings["n_part_per_group"]],
        "manuals": manuals_by_position(project),
        "settings": settings,
        "return_full": True,
        "algorithm": algorithm,
    }


@registry.method(
    "allocation.run",
    params=RunParams,
    progress=True,
    mutating=True,
    invalidates=(
        "results.tree",
        "results.grid",
        "results.summary",
        "export.tree",
        "generate.settings",
    ),
)
def run(
    ctx: EngineContext, p: RunParams, progress: ProgressSink
) -> dict[str, Any]:
    """Generate the rounds and file them into a (new or chosen) setup."""
    project = ctx.project
    pdata = project.require_data()
    target = project.get_setup(p.setup_id) if p.setup_id is not None else None
    size = project.settings["n_part_per_group"]
    if size > len(pdata):
        raise UserError(
            f"The group size ({size}) is larger than the number of "
            f"participants ({len(pdata)})."
        )
    groups = n_groups(project)
    too_high = {g for g in project.manuals.values() if g >= groups}
    if too_high:
        raise UserError(
            "A manual assignment refers to a group that does not exist "
            f"for a group size of {size} (there are {groups} groups). "
            "Please remove or change it."
        )

    # Snapshot first: cancelling terminates the worker, and the client
    # rehydrates a fresh one from these bytes.
    progress.snapshot(ctx.projects.snapshot())
    progress.phase("preparing")
    call = build_call(project)
    algorithm: Algorithm = call["algorithm"]
    call["progress_func"] = progress.as_groupselect_func(
        "round" if algorithm != Algorithm.Legacy else "attempts",
        steps=(
            project.settings["n_allocations"]
            if algorithm != Algorithm.Legacy
            else None
        ),
    )

    try:
        _, _, result = allocate_pandas(**call)
    except TypeError as ex:
        if call["manuals"]:
            raise UserError(
                "The chosen algorithm cannot handle manual assignments "
                "in this version of groupselect. Remove them or use "
                f"another algorithm. ({ex})"
            ) from ex
        raise
    except Exception as ex:
        if type(ex) is Exception:  # groupselect's way of saying "bad input"
            raise UserError(
                f"An error occurred during allocation: {ex}"
            ) from ex
        raise

    progress.phase("scoring")
    field_ids = [f for f, _ in tables.display_fields(project)]
    diversity, meeting = scores.ensemble_scores(
        project.pdata_mapped, field_ids, result.ensemble
    )

    progress.phase("storing")
    if target is None:
        target = GSSetup(project.next_setup_name(), project.next_id())
        project.setups.append(target)
    first_new = len(target.allocations)
    target.add_allocations(result.ensemble, project.next_id)
    project.selected_setup = target.setup_id
    project.selected_allocation = None
    return {
        "setup_id": target.setup_id,
        "allocation_ids": target.allocation_ids[first_new:],
        "diversity": scores.pct(diversity),
        "meeting": scores.pct(meeting),
    }


__all__ = ["FieldMode", "RESULT_VIEWS"]
