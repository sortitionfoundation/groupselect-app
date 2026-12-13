"""Example participants' data (bundled CSVs and synthetic samples)."""

from pathlib import Path
from typing import Any, Self

import pandas as pd
from groupselect.examples import DATA_DIR, generate_participants

from base_app.errors import NotFoundError
from groupselect_engine.model.data_source import DataSource, to_text_frame

SYNTHETIC_SIZES = (20, 40, 60, 80, 100)

# Three fields each with 2, 3, 4 and 5 features -- 12 fields in all.
_FIELD_FEATURE_COUNTS = [2, 2, 2, 3, 3, 3, 4, 4, 4, 5, 5, 5]


def predefined_names() -> list[str]:
    """File names of the example CSVs bundled with groupselect."""
    return sorted(p.name for p in Path(DATA_DIR).glob("*.csv"))


def _build_predefined(name: str) -> pd.DataFrame:
    if name not in predefined_names():
        raise NotFoundError(f"There is no example dataset {name!r}.")
    return pd.read_csv(Path(DATA_DIR) / name, dtype=str)


def _build_synthetic(n: int) -> pd.DataFrame:
    """A fresh random dataset: 12 diversity fields plus a label column.

    Fields are "Field A".."Field L" with values "Feature A1", "Feature A2",
    ...; the first column, "Participant", is "Person 1", "Person 2", ...
    """
    codes = generate_participants(
        n_participants=n,
        n_div_fields=len(_FIELD_FEATURE_COUNTS),
        n_field_features=_FIELD_FEATURE_COUNTS,
    )
    letters = [chr(ord("A") + i) for i in range(len(_FIELD_FEATURE_COUNTS))]
    data: dict[str, list[str]] = {
        "Participant": [f"Person {i + 1}" for i in range(n)]
    }
    for letter, column in zip(letters, codes.T):
        data[f"Field {letter}"] = [
            f"Feature {letter}{code + 1}" for code in column
        ]
    return pd.DataFrame(data)


def _as_source_frame(
    df: pd.DataFrame,
) -> tuple[pd.DataFrame, dict[int, str | None]]:
    """Final frame (int column ids, 1-based rows) and its naming."""
    names = [str(c) for c in df.columns]
    df = to_text_frame(df)
    df.columns = range(len(names))
    # Rows are numbered from 1, matching a real file import.
    df.index = df.index + 1
    return df, dict(enumerate(names))


class ExampleDataSource(DataSource):
    """Loaded on the spot: no file to preview, no columns to choose."""

    kind = "example"

    def __init__(
        self,
        example: dict[str, Any],
        imported_data: pd.DataFrame,
        column_naming: dict[int, str | None],
    ):
        """Bind built data to the recipe that made it."""
        super().__init__(imported_data, column_naming)
        self.example = example

    @classmethod
    def predefined(cls, name: str) -> Self:
        """One of the bundled example CSVs."""
        return cls._make({"type": "predefined", "name": name})

    @classmethod
    def synthetic(cls, n: int) -> Self:
        """A random synthetic dataset of `n` participants."""
        if n not in SYNTHETIC_SIZES:
            raise NotFoundError(
                f"Synthetic datasets come in sizes {SYNTHETIC_SIZES}."
            )
        return cls._make({"type": "synthetic", "n": n})

    @classmethod
    def default(cls) -> Self:
        """The default example dataset."""
        return cls.predefined("default.csv")

    @classmethod
    def _make(cls, example: dict[str, Any]) -> Self:
        frame, naming = _as_source_frame(_build(example))
        return cls(example, frame, naming)

    @property
    def title(self) -> str:
        """A short label identifying this example dataset."""
        if self.example["type"] == "predefined":
            return f"Example data: {self.example['name']}"
        return f"Synthetic dataset ({self.example['n']} participants)"

    def reload(self) -> None:
        """Rebuild: same CSV again, or a fresh random sample."""
        frame, naming = _as_source_frame(_build(self.example))
        self.set_data(frame, naming)

    def to_dict(self) -> dict[str, Any]:
        """Return plain data for the project file."""
        return {**self._base_dict(), "example": dict(self.example)}

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """Rebuild from stored values (synthetic data is not reproducible)."""
        frame, naming = cls._load_common(data)
        example = data["example"]
        if example.get("type") not in ("predefined", "synthetic"):
            raise ValueError(f"unknown example {example!r}")
        return cls(dict(example), frame, naming)


def _build(example: dict[str, Any]) -> pd.DataFrame:
    if example["type"] == "predefined":
        return _build_predefined(example["name"])
    return _build_synthetic(example["n"])
