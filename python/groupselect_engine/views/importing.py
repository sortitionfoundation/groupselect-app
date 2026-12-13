"""View of the import dialog: a parameterised, pure preview of a file."""

from dataclasses import dataclass, field
from typing import Any

import datahandling
from datahandling import FileType

from base_app.data.frame import frame_window
from base_app.views.window import data_token
from groupselect_engine.context import EngineContext
from groupselect_engine.helpers import QUOTE_OPTIONS, SEP_OPTIONS
from groupselect_engine.methods.importing import file_config
from groupselect_engine.registry import views


@dataclass
class PreviewParams:
    """Params of ``import.preview``."""

    file_token: str
    config: dict[str, Any] = field(default_factory=dict)
    row0: int = 0
    rows: int = 200
    col0: int = 0
    cols: int | None = None


@views.view("import.preview", params=PreviewParams, inline=False)
def preview(ctx: EngineContext, p: PreviewParams) -> dict:
    """The whole sheet as it would be read (rows numbered as in Excel).

    Pure: a function of the uploaded bytes and the settings only, never
    invalidated by a mutation. `suggested` holds what the dialog would
    pre-fill (first data row below an assumed heading row, last row).
    """
    raw = ctx.uploads.get(p.file_token)
    config = file_config(p.config)
    df = ctx.preview_frame(p.file_token, config)
    is_excel = raw.file_type is FileType.XLS
    n_rows = len(df)
    return {
        "file_token": p.file_token,
        "fileName": raw.title,
        "fileType": raw.file_type.value,
        "sheets": datahandling.sheet_names(raw) if is_excel else None,
        "config": config.to_dict(),
        "sepOptions": SEP_OPTIONS,
        "quoteOptions": QUOTE_OPTIONS,
        "nRows": n_rows,
        "nColumns": len(df.columns),
        "columns": [
            {"index": c, "excel": datahandling.excel_col_name(c)}
            for c in df.columns
        ],
        "suggested": {
            "first": config.first or (2 if n_rows > 1 else 1),
            "last": config.last or n_rows,
        },
        "dataToken": data_token(
            raw.name,
            len(raw.data),
            config.sheet_name,
            config.sep,
            config.quotechar,
            config.decimal,
        ),
        **frame_window(df, p.row0, p.rows, p.col0, p.cols),
    }
