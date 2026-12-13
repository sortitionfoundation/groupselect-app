"""Export: build the file in the worker, hand the bytes back."""

from dataclasses import dataclass, field
from typing import Any

from base_app.errors import UserError, ValidationError
from base_app.rpc.marshal import Bytes
from groupselect_engine.compute import export
from groupselect_engine.context import EngineContext
from groupselect_engine.helpers import safe_filename
from groupselect_engine.model.export_settings import (
    FORMATS,
    GSExportSelection,
    GSExportSettings,
)
from groupselect_engine.registry import registry


@dataclass
class ExportParams:
    """Params of ``export.run``.

    `selection` is `GSExportSelection.to_dict()` data (``setups`` maps
    setup ids to ``"all"``, ``"summary_only"`` or a list of round ids).
    """

    format: str
    selection: dict[str, Any] = field(default_factory=dict)
    csv_sep: str = ";"
    csv_quote: str = '"'
    rev: int | None = None


def suggest_filename(project, file_format: str) -> str:
    """A default file name, from the data's title."""
    title = project.source.title if project.source else "GroupSelect"
    stem = title.rsplit(".", 1)[0] if "." in title else title
    return f"{safe_filename(stem)} - GroupSelect.{file_format}"


def _run(ctx: EngineContext, settings: GSExportSettings) -> dict[str, Any]:
    project = ctx.project
    project.require_data()
    data, mime = export.export_bytes(project, settings)
    project.export_settings = settings
    return {
        "fileName": suggest_filename(project, settings.file_format),
        "mime": mime,
        "bytes": Bytes(data),
    }


_INVALIDATES = ("app.status", "export.tree")


@registry.method(
    "export.run",
    params=ExportParams,
    mutating=True,
    invalidates=_INVALIDATES,
)
def export_run(ctx: EngineContext, p: ExportParams) -> dict[str, Any]:
    """Export as chosen; remember the choice for "repeat last export"."""
    if p.format not in FORMATS:
        raise ValidationError(
            f"Unknown export format {p.format!r}.",
            {"errors": [{"field": "format", "message": "unknown format"}]},
        )
    for key, value in (("csv_sep", p.csv_sep), ("csv_quote", p.csv_quote)):
        if len(value) != 1:
            raise ValidationError(
                f"{key} must be a single character.",
                {"errors": [{"field": key, "message": "one character"}]},
            )
    try:
        selection = GSExportSelection.from_dict(p.selection)
    except (ValueError, TypeError, AttributeError) as ex:
        raise ValidationError(
            f"Invalid export selection ({ex}).",
            {"errors": [{"field": "selection", "message": str(ex)}]},
        ) from ex
    if selection.is_empty():
        raise UserError("Nothing is selected for export.")
    return _run(
        ctx, GSExportSettings(p.format, p.csv_sep, p.csv_quote, selection)
    )


@registry.method("export.repeat", mutating=True, invalidates=_INVALIDATES)
def export_repeat(ctx: EngineContext, _p) -> dict[str, Any]:
    """Repeat the last export; new setups/rounds are picked up."""
    settings = ctx.project.export_settings
    if settings is None:
        raise UserError("There is no previous export to repeat.")
    return _run(ctx, settings)
