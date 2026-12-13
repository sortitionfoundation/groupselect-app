"""Allocation settings: defaults, per-algorithm relevance, validation."""

import copy
from dataclasses import dataclass
from typing import Any

from groupselect import Algorithm

from base_app.errors import ValidationError

settings_template: dict[str, Any] = {
    "n_part_per_group": 8,
    "n_allocations": 3,
    "n_attempts": 100,
    "seed": 0,
    "algorithm": Algorithm.HERMES.name,
    "pareto_probs": {},
    "pareto_prob": 0.5,
    "swap_rounds": 1,
    "cluster_tables": 2,
}

# Which allocation settings each algorithm actually reads (derived from the
# keyword arguments each `groupselect.algorithms.algorithm_*` function
# accepts, beyond the arguments every algorithm takes). Used to grey out
# settings that have no effect on the chosen algorithm.
ALGORITHM_SETTINGS: dict[Algorithm, set[str]] = {
    Algorithm.Legacy: {"n_attempts", "seed"},
    Algorithm.DREAM: {"seed", "pareto_prob", "swap_rounds", "cluster_tables"},
    Algorithm.HERMES: {
        "seed",
        "pareto_probs",
        "swap_rounds",
        "cluster_tables",
    },
}

#: The slider range of the diversity weights (groupselect requires it).
PARETO_MAX = 0.5

#: Settings the user edits one at a time (``pareto_probs`` has its own
#: method, because it is keyed by field).
EDITABLE = (
    "n_part_per_group",
    "n_allocations",
    "n_attempts",
    "seed",
    "algorithm",
    "pareto_prob",
    "swap_rounds",
    "cluster_tables",
)


@dataclass(frozen=True)
class _Spec:
    kind: type
    minimum: float | None = None
    maximum: float | None = None


_SPECS: dict[str, _Spec] = {
    "n_part_per_group": _Spec(int, 1),
    "n_allocations": _Spec(int, 1),
    "n_attempts": _Spec(int, 1),
    "seed": _Spec(int, 0),
    "pareto_prob": _Spec(float, 0.0, PARETO_MAX),
    "swap_rounds": _Spec(int, 1),
    "cluster_tables": _Spec(int, 1),
}


def _fail(key: str, message: str) -> ValidationError:
    return ValidationError(
        message, {"errors": [{"field": key, "message": message}]}
    )


def default_settings() -> dict[str, Any]:
    """Return a fresh copy of the defaults (``pareto_probs`` is nested)."""
    return copy.deepcopy(settings_template)


def validate_pareto(key: str, value: Any) -> float:
    """Return `value` as a float in [0, 0.5] (groupselect needs a float)."""
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _fail(key, "must be a number")
    value = float(value)
    if not 0.0 <= value <= PARETO_MAX:
        raise _fail(key, f"must be between 0 and {PARETO_MAX}")
    return value


def validate_setting(key: str, value: Any) -> Any:
    """Return `value` coerced and range-checked for setting `key`."""
    if key == "algorithm":
        if value not in Algorithm.__members__:
            options = ", ".join(Algorithm.__members__)
            raise _fail(key, f"must be one of {options}")
        return value
    spec = _SPECS.get(key)
    if spec is None:
        raise _fail(key, "unknown setting")
    if spec.kind is float:
        return validate_pareto(key, value)
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise _fail(key, "must be a whole number")
    if isinstance(value, float):
        if not value.is_integer():
            raise _fail(key, "must be a whole number")
        value = int(value)
    if spec.minimum is not None and value < spec.minimum:
        raise _fail(key, f"must be at least {int(spec.minimum)}")
    return value


def normalise_settings(raw: dict[str, Any]) -> dict[str, Any]:
    """Backfill keys missing from an older file with their defaults."""
    settings = default_settings()
    for key, value in raw.items():
        settings[key] = value
    return settings
