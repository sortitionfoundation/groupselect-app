"""Importing participants' data: upload, preview helpers, commit, examples."""

from dataclasses import dataclass, field
from typing import Any

import datahandling
from datahandling import DataSource as RawFile
from datahandling import FileConfig, FileType

from base_app.errors import UserError, ValidationError
from base_app.views.registry import ALL
from groupselect_engine.context import EngineContext
from groupselect_engine.errors import user_errors
from groupselect_engine.model.data_source import DataSource
from groupselect_engine.model.example_source import (
    SYNTHETIC_SIZES,
    ExampleDataSource,
    predefined_names,
)
from groupselect_engine.model.file_source import FileDataSource
from groupselect_engine.model.project import GSProject
from groupselect_engine.registry import registry


@dataclass
class UploadParams:
    """Params of ``importing.upload``."""

    file_name: str
    bytes: bytes


@dataclass
class TokenParams:
    """Params naming an uploaded file."""

    file_token: str


@dataclass
class HeadingsParams:
    """Params of ``importing.detectHeadings``."""

    file_token: str
    row: int
    columns: list[int]
    config: dict[str, Any] = field(default_factory=dict)


@dataclass
class ColumnChoice:
    """One column the user keeps, with its (optional) name."""

    index: int
    name: str | None = None


@dataclass
class CommitParams:
    """Params of ``importing.commit``."""

    file_token: str
    columns: list[ColumnChoice]
    config: dict[str, Any] = field(default_factory=dict)


@dataclass
class UpdateParams:
    """Params of ``importing.update`` (a token is needed for files)."""

    file_token: str | None = None


@dataclass
class ExampleParams:
    """Params of ``importing.loadExample``."""

    kind: str = "default"  # "default" | "predefined" | "synthetic"
    name: str | None = None
    n: int | None = None


def file_config(raw: dict[str, Any] | None) -> FileConfig:
    """Build a `FileConfig` from RPC data; problems are user errors."""
    with user_errors():
        return FileConfig.from_dict(raw or {})


def install_source(
    project: GSProject, source: DataSource, *, same_source: bool
) -> bool:
    """Make `source` the project's data; return whether results were cleared.

    Results refer to participants by row position, so they are dropped
    unless the very same source was merely refreshed with the same number
    of participants.
    """
    n_rows = len(source.imported_data)
    if n_rows == 0:
        raise UserError("The chosen rows contain no participants.")
    previous_rows = len(project.pdata) if project.has_data else None
    project.source = source
    project.reconcile()
    keep = same_source and previous_rows == n_rows
    cleared = bool(project.setups) and not keep
    if cleared:
        project.setups = []
        project.selected_setup = project.selected_allocation = None
    return cleared


@registry.method("importing.upload", params=UploadParams)
def importing_upload(ctx: EngineContext, p: UploadParams) -> dict[str, Any]:
    """Keep an uploaded file in the worker and describe it."""
    with user_errors():
        raw = RawFile(p.file_name, p.bytes)
        raw.check_readable()
        sheets = (
            datahandling.sheet_names(raw)
            if raw.file_type is FileType.XLS
            else None
        )
    return {
        "file_token": ctx.uploads.add(raw),
        "fileName": raw.title,
        "fileType": raw.file_type.value,
        "sheets": sheets,
        "size": len(raw.data),
    }


@registry.method("importing.release", params=TokenParams)
def importing_release(ctx: EngineContext, p: TokenParams) -> dict[str, Any]:
    """Forget an uploaded file (e.g. the dialog was cancelled)."""
    ctx.uploads.release(p.file_token)
    return {}


@registry.method("importing.detectHeadings", params=HeadingsParams)
def importing_detect_headings(
    ctx: EngineContext, p: HeadingsParams
) -> dict[str, Any]:
    """Read column names from a sheet row ("auto-detect headings")."""
    config = file_config(p.config)
    df = ctx.preview_frame(p.file_token, config)
    names = datahandling.detect_column_names(df, p.row, p.columns)
    return {"names": [{"index": i, "name": n} for i, n in names.items()]}


@registry.method(
    "importing.commit",
    params=CommitParams,
    mutating=True,
    invalidates=(ALL,),
)
def importing_commit(ctx: EngineContext, p: CommitParams) -> dict[str, Any]:
    """Import an uploaded file with the chosen rows, sheet and columns."""
    project = ctx.project
    if not p.columns:
        raise ValidationError(
            "Choose at least one column to import.",
            {"errors": [{"field": "columns", "message": "empty"}]},
        )
    indexes = [c.index for c in p.columns]
    if len(set(indexes)) != len(indexes):
        raise ValidationError(
            "A column was chosen twice.",
            {"errors": [{"field": "columns", "message": "duplicate"}]},
        )
    raw = ctx.uploads.get(p.file_token)
    config = file_config(p.config)
    naming = {c.index: (c.name or None) for c in p.columns}
    with user_errors():
        source = FileDataSource.from_import(raw, config, naming)
    cleared = install_source(project, source, same_source=False)
    ctx.forget_active_views()
    return _imported(source, cleared)


@registry.method(
    "importing.update",
    params=UpdateParams,
    mutating=True,
    invalidates=(ALL,),
)
def importing_update(ctx: EngineContext, p: UpdateParams) -> dict[str, Any]:
    """Re-import the current source with the same settings.

    For an example dataset that redraws/re-reads it; for a file, the user
    picks the (edited) file again -- the browser cannot re-read a path.
    """
    project = ctx.project
    source = project.source
    if source is None:
        raise UserError("There is no imported data to update.")
    if isinstance(source, FileDataSource):
        if p.file_token is None:
            raise UserError("Please choose the file to update from.")
        with user_errors():
            source.reload(ctx.uploads.get(p.file_token))
    elif isinstance(source, ExampleDataSource):
        source.reload()
    cleared = install_source(project, source, same_source=True)
    return _imported(source, cleared)


@registry.method(
    "importing.loadExample",
    params=ExampleParams,
    mutating=True,
    invalidates=(ALL,),
)
def importing_load_example(
    ctx: EngineContext, p: ExampleParams
) -> dict[str, Any]:
    """Load an example dataset: default, a bundled CSV or synthetic."""
    project = ctx.project
    if p.kind == "default":
        source = ExampleDataSource.default()
    elif p.kind == "predefined" and p.name:
        source = ExampleDataSource.predefined(p.name)
    elif p.kind == "synthetic" and p.n is not None:
        source = ExampleDataSource.synthetic(p.n)
    else:
        raise ValidationError(
            "Unknown example dataset.",
            {"errors": [{"field": "kind", "message": "invalid"}]},
        )
    cleared = install_source(project, source, same_source=False)
    ctx.forget_active_views()
    return _imported(source, cleared)


@registry.method("importing.exampleCatalog")
def importing_example_catalog(ctx: EngineContext, _p) -> dict[str, Any]:
    """The example datasets on offer (for the Data > Load example menu)."""
    return {
        "default": "default.csv",
        "predefined": predefined_names(),
        "synthetic": list(SYNTHETIC_SIZES),
    }


def _imported(source: DataSource, cleared: bool) -> dict[str, Any]:
    return {
        "title": source.title,
        "rows": len(source.imported_data),
        "columns": len(source.column_naming),
        "resultsCleared": cleared,
    }
