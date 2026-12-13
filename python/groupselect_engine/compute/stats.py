"""THE statistics text blocks, shared by the screen views and the export.

Three copies of this logic used to exist (the export, the summary model and
the results model), kept apart only because the Qt models had side effects.
These are pure functions of the mapped data and the displayed fields.

Two per-group variants are kept on purpose (see ``docs/preserved-quirks``):
the *screen* one reindexes to show zero-count terms as whole numbers; the
*export* one does not and shows one-decimal counts.
"""

from collections.abc import Sequence

import numpy as np
import pandas as pd

Field = tuple[int, str]  # (column id, display name)


def _subset(
    pdata_mapped: pd.DataFrame, field_id: int, positions: Sequence[int] | None
) -> pd.Series:
    column = pdata_mapped[field_id]
    return column if positions is None else column.iloc[positions]


def field_blocks(
    pdata_mapped: pd.DataFrame,
    fields: Sequence[Field],
    positions: Sequence[int] | None,
    avg_size: float,
    total: int,
    show_percent: bool = False,
) -> list[str]:
    r"""One ``"<field>:\n<n> <term>\n..."`` block per displayed field.

    Counts are scaled to `avg_size` participants (``n * avg_size / total``);
    with `show_percent` each line is prefixed by the term's share of `total`,
    e.g. ``"49.3% (3.9) Male"``.
    """
    per_term_factor = avg_size / total if total else 0.0
    blocks = []
    for field_id, name in fields:
        counts = _subset(pdata_mapped, field_id, positions).value_counts()
        if show_percent:
            lines = (
                f"{count / total * 100:.1f}% "
                f"({count * per_term_factor:.1f}) {term}"
                for term, count in counts.items()
            )
        else:
            lines = (
                f"{count * per_term_factor:.1f} {term}"
                for term, count in counts.items()
            )
        blocks.append(f"{name}:\n" + "\n".join(lines))
    return blocks


def combine(head: str, total: int, subheader: str | None, blocks) -> str:
    r"""``"<head>:\n<total>\n\n[<subheader>\n\n]<block>\n\n<block>..."``."""
    parts = [f"{head}:\n{total}"]
    if subheader is not None:
        parts.append(subheader)
    return "\n\n".join(parts + list(blocks))


def population_block(
    pdata_mapped: pd.DataFrame,
    fields: Sequence[Field],
    avg_n_groups: float,
    group_size: int,
) -> str:
    """The whole population, in percent and as counts per average group."""
    total = len(pdata_mapped)
    blocks = field_blocks(
        pdata_mapped,
        fields,
        None,
        total / avg_n_groups,
        total,
        show_percent=True,
    )
    subheader = f"Shares among participants (for group size of {group_size}):"
    return combine("Population", total, subheader, blocks)


def allocation_positions(groups: Sequence[Sequence[int]]) -> np.ndarray:
    """All participants of an allocation, concatenated."""
    return np.concatenate(groups)


def allocation_block(
    pdata_mapped: pd.DataFrame,
    fields: Sequence[Field],
    groups: Sequence[Sequence[int]],
    subheader: str | None,
) -> str:
    """One allocation's average-over-groups breakdown ("Total size")."""
    positions = allocation_positions(groups)
    total = len(positions)
    blocks = field_blocks(
        pdata_mapped, fields, positions, total / len(groups), total
    )
    return combine("Total size", total, subheader, blocks)


def group_block_export(
    pdata_mapped: pd.DataFrame,
    fields: Sequence[Field],
    group: Sequence[int],
) -> str:
    """One group's breakdown as exported: no zero-count terms."""
    blocks = field_blocks(
        pdata_mapped, fields, list(group), len(group), len(group)
    )
    return combine("Group size", len(group), None, blocks)


def group_block_screen(
    pdata_mapped: pd.DataFrame,
    fields: Sequence[Field],
    group: Sequence[int],
) -> str:
    """One group's breakdown on screen: every term, zero counts included."""
    parts = [f"Group size:\n{len(group)}"]
    for field_id, name in fields:
        counts = (
            pdata_mapped[field_id]
            .iloc[list(group)]
            .value_counts()
            .reindex(pdata_mapped[field_id].unique(), fill_value=0)
        )
        lines = "\n".join(f"{count} {term}" for term, count in counts.items())
        parts.append(f"{name}:\n{lines}")
    return "\n\n".join(parts)
