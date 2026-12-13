"""Small helpers shared by several methods/views modules."""

import re
from math import ceil

import pandas as pd
from datahandling import FILE_QUOTE_OPTIONS, FILE_SEP_OPTIONS

from base_app.errors import NotFoundError, UserError
from groupselect_engine.model.project import GSProject


def field_ref(project: GSProject, field_id: int) -> dict:
    """``{field_id, name, excel}`` for one column."""
    from datahandling import excel_col_name

    return {
        "field_id": field_id,
        "name": project.column_name(field_id),
        "excel": excel_col_name(field_id),
    }


def require_column(project: GSProject, field_id: int) -> None:
    """Raise `NotFoundError` unless `field_id` is a current column."""
    project.require_data()
    if field_id not in project.column_naming:
        raise NotFoundError(f"There is no column with id {field_id}.")


def n_groups(project: GSProject) -> int:
    """How many groups the current group size gives (``ceil(n / size)``)."""
    return ceil(len(project.pdata) / project.settings["n_part_per_group"])


def raw_label(project: GSProject, label: int) -> str:
    """A participant's label from the *raw* data, as the manuals list uses.

    (The results tables label from the mapped data instead; both kept.)
    """
    fields = project.label_fields()
    if not fields:
        return str(label)
    values = project.pdata.loc[label, fields]
    text = " ".join("" if pd.isna(v) else str(v) for v in values)
    return f"{text} ({label})"


def option_list(options: dict[str, str]) -> list[dict[str, str]]:
    """A ``{value: label}`` dict as an ordered list of records."""
    return [{"value": k, "label": v} for k, v in options.items()]


SEP_OPTIONS = option_list(FILE_SEP_OPTIONS)
QUOTE_OPTIONS = option_list(FILE_QUOTE_OPTIONS)

_BAD_FILENAME = re.compile(r'[\\/:*?"<>|\x00-\x1f]')


def safe_filename(text: str) -> str:
    """Strip characters that are invalid in file names."""
    cleaned = _BAD_FILENAME.sub("", text).strip(" .")
    return cleaned or "GroupSelect"


def require_setup_with_rounds(project: GSProject, setup_id: int):
    """Return the setup, which must exist."""
    return project.get_setup(setup_id)


def user_error_if(condition: bool, message: str) -> None:
    """Raise `UserError(message)` when `condition` holds."""
    if condition:
        raise UserError(message)
