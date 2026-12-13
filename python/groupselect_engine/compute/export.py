"""Resolving an export selection into tables, and writing them out."""

import io

import pandas as pd

from base_app.errors import UserError
from groupselect_engine.compute import tables
from groupselect_engine.model.export_settings import (
    GSExportSelection,
    GSExportSettings,
)
from groupselect_engine.model.project import GSProject

# Characters not allowed in an Excel sheet name, plus its length limit.
_INVALID_SHEET_CHARS = set(":\\/?*[]")
_MAX_SHEET_NAME_LEN = 31

MIME_XLSX = (
    "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
)
MIME_CSV = "text/csv"


def sanitize_sheet_name(name: str) -> str:
    """Remove characters Excel forbids in sheet names."""
    cleaned = "".join(c for c in name if c not in _INVALID_SHEET_CHARS)
    return cleaned.strip() or "Sheet"


def unique_sheet_name(name: str, used: set[str]) -> str:
    """A valid sheet name not yet in `used` (which it is added to)."""
    base = sanitize_sheet_name(name)[:_MAX_SHEET_NAME_LEN]
    candidate = base
    n = 2
    while candidate in used:
        suffix = f" ({n})"
        candidate = base[: _MAX_SHEET_NAME_LEN - len(suffix)] + suffix
        n += 1
    used.add(candidate)
    return candidate


def resolve_components(
    project: GSProject, selection: GSExportSelection
) -> list[tuple[str, pd.DataFrame]]:
    """Expand a selection into the concrete ``(name, table)`` pairs.

    Always walks the *current* setups, so a repeated export picks up setups
    and rounds added since (for the ``"all"``/``all_results`` scopes).
    Setups/allocations that no longer exist are silently skipped.
    """
    components: list[tuple[str, pd.DataFrame]] = []

    if selection.raw_data and project.pdata is not None:
        components.append(("Raw Data", tables.raw_table(project)))
    if selection.mapped_data and project.pdata_mapped is not None:
        components.append(("Mapped Data", tables.mapped_table(project)))
    if selection.terminology and project.pdata is not None:
        components.append(
            ("Terminology", tables.terminology_table(project))
        )

    for setup in project.setups:
        scope = (
            "all"
            if selection.all_results
            else selection.setups.get(setup.setup_id)
        )
        if scope is None:
            continue

        if scope in ("all", "summary_only") and setup.allocations:
            components.append(
                (
                    f"{setup.name} - Summary",
                    tables.summary_table(project, setup),
                )
            )

        if scope == "all":
            wanted = set(setup.allocation_ids)
        elif isinstance(scope, set):
            wanted = scope
        else:
            wanted = set()

        for allocation in setup.allocations:
            if allocation.allocation_id in wanted:
                components.append(
                    (
                        f"{setup.name} - {allocation.name}",
                        tables.allocation_table(project, allocation),
                    )
                )
    return components


def export_bytes(
    project: GSProject, settings: GSExportSettings
) -> tuple[bytes, str]:
    """Write the selected components; return ``(file bytes, mime type)``."""
    components = resolve_components(project, settings.selection)
    if not components:
        raise UserError(
            "Nothing to export -- the selected item(s) may have been "
            'renamed or deleted. Please use "Export as..." again to '
            "choose what to export."
        )

    if settings.file_format == "csv":
        _, table = components[0]
        text = table.to_csv(
            sep=settings.csv_sep,
            quotechar=settings.csv_quote,
            index=False,
            lineterminator="\n",
        )
        return text.encode("utf-8"), MIME_CSV

    buffer = io.BytesIO()
    used: set[str] = set()
    with pd.ExcelWriter(buffer, engine="openpyxl") as writer:
        for raw_name, table in components:
            table.to_excel(
                writer,
                sheet_name=unique_sheet_name(raw_name, used),
                index=False,
            )
    return buffer.getvalue(), MIME_XLSX
