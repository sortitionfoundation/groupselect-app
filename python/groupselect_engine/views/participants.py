"""Views of the Participants tab."""

from dataclasses import dataclass

from base_app.data.frame import frame_window
from groupselect_engine.compute.mapped import sync_terms
from groupselect_engine.context import EngineContext
from groupselect_engine.helpers import field_ref, require_column
from groupselect_engine.registry import views


@dataclass
class PageParams:
    """Params of ``participants.page`` (a window into the raw data)."""

    row0: int = 0
    rows: int = 200
    col0: int = 0
    cols: int | None = None


@dataclass
class FieldViewParams:
    """Params naming one column."""

    field_id: int


@views.view("participants.meta")
def meta(ctx: EngineContext, _p) -> dict:
    """What the data grid needs to lay itself out."""
    project = ctx.project
    if not project.has_data:
        return {
            "hasData": False,
            "title": None,
            "kind": None,
            "nRows": 0,
            "columns": [],
            "dataToken": None,
        }
    return {
        "hasData": True,
        "title": project.source.title,
        "kind": project.source.kind,
        "nRows": len(project.pdata),
        "columns": [field_ref(project, c) for c in project.column_naming],
        "dataToken": project.source.token(),
    }


@views.view("participants.page", params=PageParams, inline=False)
def page(ctx: EngineContext, p: PageParams) -> dict:
    """A window of the raw data, column-major.

    Read-only over the *raw* data, so editing terms never invalidates it;
    the token only changes on import or column changes.
    """
    project = ctx.project
    project.require_data()
    window = frame_window(project.pdata, p.row0, p.rows, p.col0, p.cols)
    return {"dataToken": project.source.token(), **window}


@views.view("participants.fields")
def fields(ctx: EngineContext, _p) -> dict:
    """The list of columns, for the Fields subtab."""
    project = ctx.project
    return {"fields": [field_ref(project, c) for c in project.column_naming]}


@views.view("participants.terms", params=FieldViewParams)
def terms(ctx: EngineContext, p: FieldViewParams) -> dict:
    """The term table of one column: raw values found and term used.

    Computed fresh from the data and any edits, with nothing stored as a
    side effect of looking (the old app stored the list on first view).
    """
    project = ctx.project
    require_column(project, p.field_id)
    pairs = sync_terms(
        project.pdata[p.field_id].tolist(),
        project.terms.get(p.field_id, []),
    )
    return {
        **field_ref(project, p.field_id),
        "terms": [{"found": f, "used": u} for f, u in pairs],
    }
