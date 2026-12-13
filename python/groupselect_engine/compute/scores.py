"""Diversity and meeting scores, and their one text format."""

from collections.abc import Sequence

import pandas as pd
from groupselect import AllocationEnsemble
from groupselect.allocation import Allocation, ParticipantGroup


def pct(score: float) -> str:
    """Format a score in [0, 1] as a percentage, e.g. ``49.3%``."""
    return f"{score:.1%}"


def people_data(
    pdata_mapped: pd.DataFrame, field_ids: Sequence[int]
) -> pd.DataFrame:
    """The mapped data restricted to the displayed fields."""
    return pdata_mapped[list(field_ids)]


def as_allocation(groups: Sequence[Sequence[int]]) -> Allocation:
    """Groupselect's `Allocation` for a list of groups of positions."""
    return Allocation(ParticipantGroup(g) for g in groups)


def allocation_diversity(
    pdata_mapped: pd.DataFrame,
    field_ids: Sequence[int],
    groups: Sequence[Sequence[int]],
) -> float:
    """Diversity score of one allocation.

    There is no meeting score here: that only means something across
    several allocations.
    """
    ensemble = AllocationEnsemble([as_allocation(groups)])
    return ensemble.calc_diversity_norm_score(
        people_data(pdata_mapped, field_ids)
    )


def ensemble_scores(
    pdata_mapped: pd.DataFrame,
    field_ids: Sequence[int],
    ensemble: AllocationEnsemble,
) -> tuple[float, float]:
    """Return ``(diversity, meeting)`` for a whole ensemble."""
    diversity = ensemble.calc_diversity_norm_score(
        people_data(pdata_mapped, field_ids)
    )
    return diversity, ensemble.calc_meeting_norm_score()
