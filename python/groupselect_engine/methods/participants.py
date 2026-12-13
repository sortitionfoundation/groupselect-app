"""Participants tab: column names, terms, hover tooltips."""

from dataclasses import dataclass

from base_app.errors import NotFoundError, UserError
from groupselect_engine.compute.mapped import sync_terms
from groupselect_engine.context import EngineContext
from groupselect_engine.helpers import require_column
from groupselect_engine.registry import RESULT_VIEWS, registry

#: Views affected by a change of the columns or their names.
_COLUMN_VIEWS = (
    "participants.meta",
    "participants.page",
    "participants.fields",
    "participants.terms",
    "fields.usage",
    "generate.settings",
    "generate.manuals",
    *RESULT_VIEWS,
)


@dataclass
class RenameParams:
    """Params of ``participants.renameColumn``."""

    field_id: int
    name: str | None = None
    rev: int | None = None


@dataclass
class FieldParams:
    """Params naming one column."""

    field_id: int
    rev: int | None = None


@dataclass
class SetTermParams:
    """Params of ``participants.setTerm``."""

    field_id: int
    found: str
    used: str
    rev: int | None = None


@dataclass
class TooltipParams:
    """Params of ``participants.tooltip``."""

    row_position: int


@registry.method(
    "participants.renameColumn",
    params=RenameParams,
    mutating=True,
    invalidates=_COLUMN_VIEWS,
)
def rename_column(ctx: EngineContext, p: RenameParams) -> dict:
    """Rename a column; an empty name reverts to its spreadsheet letters."""
    project = ctx.project
    require_column(project, p.field_id)
    project.source.rename_column(p.field_id, (p.name or "").strip() or None)
    return {"field_id": p.field_id}


@registry.method(
    "participants.disableColumn",
    params=FieldParams,
    mutating=True,
    invalidates=_COLUMN_VIEWS,
)
def disable_column(ctx: EngineContext, p: FieldParams) -> dict:
    """Drop a column from the project."""
    project = ctx.project
    require_column(project, p.field_id)
    project.source.disable_column(p.field_id)
    project.reconcile()
    return {"field_id": p.field_id}


@registry.method(
    "participants.setTerm",
    params=SetTermParams,
    mutating=True,
    invalidates=(
        "participants.terms",
        "generate.manuals",
        *RESULT_VIEWS,
    ),
)
def set_term(ctx: EngineContext, p: SetTermParams) -> dict:
    """Map a raw value found in a column to the term to use for it."""
    project = ctx.project
    require_column(project, p.field_id)
    terms = sync_terms(
        project.pdata[p.field_id].tolist(),
        project.terms.get(p.field_id, []),
    )
    for i, (found, _used) in enumerate(terms):
        if found == p.found:
            terms[i] = (found, p.used)
            break
    else:
        raise NotFoundError(f"The value {p.found!r} does not occur in it.")
    project.terms[p.field_id] = terms
    return {"field_id": p.field_id}


@registry.method(
    "participants.resetTerms",
    params=FieldParams,
    mutating=True,
    invalidates=(
        "participants.terms",
        "generate.manuals",
        *RESULT_VIEWS,
    ),
)
def reset_terms(ctx: EngineContext, p: FieldParams) -> dict:
    """Forget all term mappings of a column."""
    project = ctx.project
    require_column(project, p.field_id)
    project.terms.pop(p.field_id, None)
    return {"field_id": p.field_id}


@registry.method("participants.tooltip", params=TooltipParams)
def tooltip(ctx: EngineContext, p: TooltipParams) -> dict:
    """The hover text of a participant: their displayed fields.

    Fetched on demand (and cached by the client by row position): built
    eagerly it would be ``n_participants x n_fields`` strings.
    """
    project = ctx.project
    pdata_mapped = project.pdata_mapped
    if pdata_mapped is None:
        raise UserError("No participants' data has been imported.")
    if not 0 <= p.row_position < len(pdata_mapped):
        raise NotFoundError(f"There is no participant {p.row_position}.")
    row = pdata_mapped.iloc[p.row_position]
    text = "\n".join(
        f"{project.column_name(f)}: {row[f]}" for f in project.fields_display()
    )
    return {"text": text}
