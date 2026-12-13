"""Generate tab, field lists: which column is used for what."""

from dataclasses import dataclass

from base_app.errors import ValidationError
from groupselect_engine.context import EngineContext
from groupselect_engine.helpers import require_column
from groupselect_engine.model.field_mode import GSAppFieldMode
from groupselect_engine.registry import RESULT_VIEWS, registry


@dataclass
class MoveFieldParams:
    """Params of ``fields.move``.

    `index` is the insertion point in the *target list as it was shown*
    (before the move); ``None`` appends.
    """

    field_id: int
    mode: str
    index: int | None = None
    rev: int | None = None


@registry.method(
    "fields.move",
    params=MoveFieldParams,
    mutating=True,
    invalidates=(
        "fields.usage",
        "generate.settings",
        "generate.manuals",
        *RESULT_VIEWS,
    ),
)
def move_field(ctx: EngineContext, p: MoveFieldParams) -> dict:
    """Move a column to a usage list (Ignore, Keep, Label, ...)."""
    project = ctx.project
    require_column(project, p.field_id)
    if p.mode not in GSAppFieldMode.__members__:
        raise ValidationError(
            f"Unknown field usage {p.mode!r}.",
            {"errors": [{"field": "mode", "message": "unknown mode"}]},
        )
    target = GSAppFieldMode[p.mode]
    usage = project.fields_usage

    source_mode = next(m for m, ids in usage.items() if p.field_id in ids)
    old_index = usage[source_mode].index(p.field_id)
    insert_at = len(usage[target]) if p.index is None else p.index
    if not 0 <= insert_at <= len(usage[target]):
        raise ValidationError(
            "The position is outside the list.",
            {"errors": [{"field": "index", "message": "out of range"}]},
        )
    # Remove first, then compute the target index *after* the removal (the
    # old app inserted at the raw drop index, which shifted by one when a
    # field was moved down within its own list).
    del usage[source_mode][old_index]
    if source_mode is target and old_index < insert_at:
        insert_at -= 1
    usage[target].insert(insert_at, p.field_id)
    return {"field_id": p.field_id, "mode": target.name}
