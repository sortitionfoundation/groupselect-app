"""Term mapping: the participants' data with the user's terms applied."""

from collections.abc import Sequence

import pandas as pd

Terms = dict[int, list[tuple[str, str]]]


def terms_fingerprint(terms: Terms) -> tuple:
    """A hashable, order-insensitive-by-key digest of all terms."""
    return tuple(
        (col, tuple((found, used) for found, used in pairs))
        for col, pairs in sorted(terms.items())
    )


def map_terms(pdata: pd.DataFrame, terms: Terms) -> pd.DataFrame:
    """Return a copy of `pdata` with each column's terms applied.

    ``Series.map`` with a dict turns any value *not listed* into ``NaN``.
    That is deliberate, preserved behaviour: correctness depends on each
    term list covering every distinct value, which `sync_terms` keeps true
    on import and on every edit.
    """
    mapped = pdata.copy()
    for col_id, pairs in terms.items():
        if col_id in mapped:
            mapped[col_id] = mapped[col_id].map(dict(pairs))
    return mapped


def sync_terms(
    values: Sequence[str], current: list[tuple[str, str]]
) -> list[tuple[str, str]]:
    """Reconcile a term list with the values now present in the data.

    Existing entries keep their order and mapping; values that vanished are
    dropped; new values are appended (sorted) mapped to themselves; the
    empty value, if present, is moved to the end. Returns a *new* list (the
    old app removed entries from the list it was iterating over).
    """
    fresh = sorted(set(values))
    fresh_set = set(fresh)
    kept = [(found, used) for found, used in current if found in fresh_set]
    known = {found for found, _ in kept}
    kept += [(value, value) for value in fresh if value not in known]
    empties = [pair for pair in kept if pair[0] == ""]
    return [pair for pair in kept if pair[0] != ""] + empties
