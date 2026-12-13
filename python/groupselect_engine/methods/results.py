"""Results tab: selection, rename, delete, drag-and-drop editing."""

from dataclasses import dataclass

from base_app.errors import UserError, ValidationError
from groupselect_engine.context import EngineContext
from groupselect_engine.registry import RESULT_VIEWS, registry

_TREE_VIEWS = ("results.tree", "export.tree", "generate.settings")


@dataclass
class SelectParams:
    """Params of ``results.select`` (``None`` setup clears the selection)."""

    setup_id: int | None = None
    allocation_id: int | None = None


@dataclass
class RenameResultParams:
    """Params of ``results.rename`` (``allocation_id=None``: the setup)."""

    setup_id: int
    name: str
    allocation_id: int | None = None
    rev: int | None = None


@dataclass
class DeleteParams:
    """Params of ``results.delete`` (``allocation_id=None``: the setup)."""

    setup_id: int
    allocation_id: int | None = None
    rev: int | None = None


@dataclass
class MoveParams:
    """Params of ``results.moveParticipant``.

    Rows are positions as shown *before* the move. `to_row` is the
    insertion point in the target group: ``to_row == len(group)`` (the spare
    row at the bottom) appends. Moving within a group inserts *before* the
    row dropped on, whichever direction.
    """

    setup_id: int
    allocation_id: int
    from_group: int
    from_row: int
    to_group: int
    to_row: int
    rev: int | None = None


@registry.method(
    "results.select",
    params=SelectParams,
    mutating=True,
    dirties=False,
    invalidates=("results.tree",),
)
def select(ctx: EngineContext, p: SelectParams) -> dict:
    """Choose what the Results tab shows: a setup, or one of its rounds."""
    project = ctx.project
    if p.setup_id is None:
        project.selected_setup = project.selected_allocation = None
        return {}
    setup = project.get_setup(p.setup_id)
    if p.allocation_id is not None:
        setup.index_of(p.allocation_id)
    project.selected_setup = p.setup_id
    project.selected_allocation = p.allocation_id
    return {}


@registry.method(
    "results.rename",
    params=RenameResultParams,
    mutating=True,
    invalidates=(*_TREE_VIEWS, "results.summary"),
)
def rename(ctx: EngineContext, p: RenameResultParams) -> dict:
    """Rename a setup or one of its rounds."""
    project = ctx.project
    name = p.name.strip()
    if not name:
        raise UserError("The name must not be empty.")
    setup = project.get_setup(p.setup_id)
    if p.allocation_id is None:
        setup.name = name
    else:
        setup.get(p.allocation_id).name = name
    return {}


@registry.method(
    "results.delete",
    params=DeleteParams,
    mutating=True,
    invalidates=(*_TREE_VIEWS, *RESULT_VIEWS),
)
def delete(ctx: EngineContext, p: DeleteParams) -> dict:
    """Delete a setup, or one of its rounds."""
    project = ctx.project
    if p.allocation_id is None:
        del project.setups[project.setup_index(p.setup_id)]
    else:
        setup = project.get_setup(p.setup_id)
        del setup.allocations[setup.index_of(p.allocation_id)]
    # Whatever was selected may be gone.
    project.selected_setup = project.selected_allocation = None
    return {}


def _check(name: str, value: int, upper: int) -> None:
    if not 0 <= value <= upper:
        raise ValidationError(
            f"{name} is outside the table.",
            {"errors": [{"field": name, "message": "out of range"}]},
        )


@registry.method(
    "results.moveParticipant",
    params=MoveParams,
    mutating=True,
    invalidates=RESULT_VIEWS,
)
def move_participant(ctx: EngineContext, p: MoveParams) -> dict:
    """Move one participant to another group or another place in theirs."""
    project = ctx.project
    allocation = project.get_setup(p.setup_id).get(p.allocation_id)
    groups = allocation.groups
    _check("from_group", p.from_group, len(groups) - 1)
    _check("to_group", p.to_group, len(groups) - 1)
    _check("from_row", p.from_row, len(groups[p.from_group]) - 1)
    _check("to_row", p.to_row, len(groups[p.to_group]))

    insert_at = p.to_row
    participant = groups[p.from_group].pop(p.from_row)
    if p.to_group == p.from_group and p.from_row < p.to_row:
        insert_at -= 1  # the removal shifted everything below it up
    groups[p.to_group].insert(insert_at, participant)
    return {
        "participant": participant,
        "to_group": p.to_group,
        "to_row": insert_at,
    }
