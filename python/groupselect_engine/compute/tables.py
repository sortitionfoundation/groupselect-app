"""The tables of an export, as DataFrames (also used for golden parity)."""

from collections.abc import Sequence

import numpy as np
import pandas as pd

from groupselect_engine.compute import scores, stats
from groupselect_engine.model.project import GSProject
from groupselect_engine.model.setup import GSAllocation, GSSetup


def display_fields(project: GSProject) -> list[stats.Field]:
    """The displayed fields as ``(id, name)``."""
    return [(f, project.column_name(f)) for f in project.fields_display()]


def display_names(project: GSProject) -> dict[int, str]:
    """Column id -> display name, for every column."""
    return {c: project.column_name(c) for c in project.column_naming}


def participant_label(
    project: GSProject, pdata_mapped: pd.DataFrame, p_index: int
) -> str:
    """A participant's label: their label fields joined, then the row no."""
    label_fields = project.label_fields()
    if label_fields:
        values = pdata_mapped.loc[p_index, label_fields]
        text = " ".join("" if pd.isna(v) else str(v) for v in values)
        return f"{text} ({p_index})"
    return str(p_index)


def raw_table(project: GSProject) -> pd.DataFrame:
    """The raw imported data, with display column names."""
    return project.pdata.rename(columns=display_names(project))


def mapped_table(project: GSProject) -> pd.DataFrame:
    """The term-mapped data, with display column names."""
    return project.pdata_mapped.rename(columns=display_names(project))


def terminology_table(project: GSProject) -> pd.DataFrame:
    """One row per (column, raw term found, term used) triple."""
    rows = []
    for col_id in project.column_naming:
        used_by_found = dict(project.terms.get(col_id, []))
        for raw_value in sorted(project.pdata[col_id].unique()):
            rows.append(
                {
                    "Column": project.column_name(col_id),
                    "Term found": raw_value,
                    "Term used": used_by_found.get(raw_value, raw_value),
                }
            )
    return pd.DataFrame(rows, columns=["Column", "Term found", "Term used"])


def allocation_table(
    project: GSProject, allocation: GSAllocation
) -> pd.DataFrame:
    """One allocation's groups as columns, like the results table."""
    groups = allocation.groups
    pdata_mapped = project.pdata_mapped
    fields = display_fields(project)

    n_participant_rows = max(len(group) for group in groups)
    group_columns = [f"Group {i + 1}" for i in range(len(groups))]
    columns = ["Overall"] + group_columns
    n_rows = n_participant_rows + 2  # + group-stats row + diversity row
    data: dict[str, list] = {col: [None] * n_rows for col in columns}

    for g_idx, group in enumerate(groups):
        for p_row, position in enumerate(group):
            data[group_columns[g_idx]][p_row] = participant_label(
                project, pdata_mapped, pdata_mapped.index[position]
            )

    data["Overall"][n_participant_rows] = stats.allocation_block(
        pdata_mapped, fields, groups, None
    )
    for g_idx, group in enumerate(groups):
        data[group_columns[g_idx]][n_participant_rows] = (
            stats.group_block_export(pdata_mapped, fields, group)
        )

    diversity = scores.allocation_diversity(
        pdata_mapped, [f for f, _ in fields], groups
    )
    data["Overall"][n_participant_rows + 1] = (
        f"Diversity:\n{scores.pct(diversity)}"
    )
    return pd.DataFrame(data)


def summary_inputs(project: GSProject, setup: GSSetup):
    """What the population column of a setup summary is computed from."""
    pdata_mapped = project.pdata_mapped
    avg_n_groups = sum(len(a.groups) for a in setup.allocations) / len(
        setup.allocations
    )
    return pdata_mapped, avg_n_groups


def summary_table(project: GSProject, setup: GSSetup) -> pd.DataFrame:
    """The setup summary: the population, then one column per allocation."""
    pdata_mapped, avg_n_groups = summary_inputs(project, setup)
    fields = display_fields(project)
    field_ids = [f for f, _ in fields]
    group_size = project.settings["n_part_per_group"]

    pop_diversity, pop_meeting = scores.ensemble_scores(
        pdata_mapped, field_ids, setup.ensemble
    )
    stats_row = {
        "All Participants": stats.population_block(
            pdata_mapped, fields, avg_n_groups, group_size
        )
    }
    metrics_row = {
        "All Participants": (
            f"Diversity:\n{scores.pct(pop_diversity)}\n\n"
            f"Meetings:\n{scores.pct(pop_meeting)}"
        )
    }
    for allocation in setup.allocations:
        stats_row[allocation.name] = stats.allocation_block(
            pdata_mapped, fields, allocation.groups, "Average over groups:"
        )
        a_diversity = scores.allocation_diversity(
            pdata_mapped, field_ids, allocation.groups
        )
        metrics_row[allocation.name] = f"Diversity:\n{scores.pct(a_diversity)}"

    columns = ["All Participants"] + setup.allocation_names
    return pd.DataFrame(
        [stats_row, metrics_row], index=["Statistics", "Metrics"]
    )[columns]


def positions_of(groups: Sequence[Sequence[int]]) -> np.ndarray:
    """All participants of an allocation, concatenated."""
    return stats.allocation_positions(groups)
