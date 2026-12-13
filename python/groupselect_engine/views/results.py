"""Views of the Results tab: tree, one round's grid, a setup's summary."""

from dataclasses import dataclass
from typing import Any

from groupselect_engine.compute import scores, stats, tables
from groupselect_engine.context import EngineContext
from groupselect_engine.registry import views


@dataclass
class GridParams:
    """Params of ``results.grid``."""

    setup_id: int
    allocation_id: int


@dataclass
class SummaryParams:
    """Params of ``results.summary``."""

    setup_id: int


@views.view("results.tree")
def tree(ctx: EngineContext, _p) -> dict:
    """Setups with their rounds, and what is currently selected."""
    project = ctx.project
    return {
        "setups": [
            {
                "setup_id": s.setup_id,
                "name": s.name,
                "allocations": [
                    {"allocation_id": a.allocation_id, "name": a.name}
                    for a in s.allocations
                ],
            }
            for s in project.setups
        ],
        "selected": (
            None
            if project.selected_setup is None
            else {
                "setup_id": project.selected_setup,
                "allocation_id": project.selected_allocation,
            }
        ),
    }


@views.view("results.grid", params=GridParams)
def grid(ctx: EngineContext, p: GridParams) -> dict:
    """One round as a table of groups, with the stats shown under it.

    ``cells[group][row]`` is the participant's label (``None`` pads short
    groups). The per-group blocks list zero-count terms; the overall block
    and the export do not (preserved behaviour, see the docs).
    """
    project = ctx.project
    allocation = project.get_setup(p.setup_id).get(p.allocation_id)
    groups = allocation.groups
    pdata_mapped = project.pdata_mapped
    fields = tables.display_fields(project)
    n_rows = max(len(g) for g in groups)

    diversity = scores.allocation_diversity(
        pdata_mapped, [f for f, _ in fields], groups
    )
    return {
        "setup_id": p.setup_id,
        "allocation_id": p.allocation_id,
        "groups": [
            {
                "index": i,
                "title": f"Group {i + 1}",
                "size": len(g),
                "statsBlock": stats.group_block_screen(
                    pdata_mapped, fields, g
                ),
            }
            for i, g in enumerate(groups)
        ],
        "rows": n_rows,
        "cells": [
            [
                tables.participant_label(
                    project, pdata_mapped, pdata_mapped.index[pos]
                )
                for pos in g
            ]
            + [None] * (n_rows - len(g))
            for g in groups
        ],
        "overallBlock": stats.allocation_block(
            pdata_mapped, fields, groups, None
        ),
        "diversityBlock": f"\n\nDiversity:\n{scores.pct(diversity)}",
        # Every group takes drops, up to and including its spare row.
        "dropTargets": [
            {"group": i, "maxRow": len(g)} for i, g in enumerate(groups)
        ],
    }


@views.view("results.summary", params=SummaryParams)
def summary(ctx: EngineContext, p: SummaryParams) -> dict[str, Any]:
    """A setup's summary: the population, then one column per round."""
    project = ctx.project
    setup = project.get_setup(p.setup_id)
    if not setup.allocations:
        return {
            "setup_id": p.setup_id,
            "name": setup.name,
            "empty": True,
            "columns": [],
            "statsRow": [],
            "metricsRow": [],
        }
    table = tables.summary_table(project, setup)
    return {
        "setup_id": p.setup_id,
        "name": setup.name,
        "empty": False,
        "columns": [{"allocation_id": None, "title": "All Participants"}]
        + [
            {"allocation_id": a.allocation_id, "title": a.name}
            for a in setup.allocations
        ],
        "statsRow": table.loc["Statistics"].tolist(),
        "metricsRow": table.loc["Metrics"].tolist(),
    }
