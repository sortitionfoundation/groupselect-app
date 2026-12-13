"""Where the participants' data came from, plus the imported frame itself.

The imported frame has the spreadsheet's 0-based column *ids* as column
labels (so a disabled column leaves a gap), 1-based row labels that equal
the row numbers shown in the UI, and text in every cell (missing cells are
``""``). It is part of the project file: original file bytes are not kept.
"""

from abc import ABC, abstractmethod
from typing import Any, ClassVar, Self

import pandas as pd

from base_app.errors import NotFoundError
from base_app.project.keys import dump_int_keys, load_int_keys
from base_app.views.window import data_token


def frame_to_dict(df: pd.DataFrame) -> dict[str, Any]:
    """Serialise a participants' frame (row-major strings)."""
    return {
        "index": [int(i) for i in df.index],
        "columns": [int(c) for c in df.columns],
        "values": df.astype(object).values.tolist(),
    }


def frame_from_dict(data: dict[str, Any]) -> pd.DataFrame:
    """Rebuild a participants' frame, checking its shape and cell types."""
    index, columns, values = data["index"], data["columns"], data["values"]
    if len(values) != len(index):
        raise ValueError("data rows and row labels differ in length")
    for row in values:
        if len(row) != len(columns):
            raise ValueError("a data row has the wrong number of cells")
        if not all(isinstance(v, str) for v in row):
            raise ValueError("data cells must be text")
    if not all(isinstance(c, int) for c in columns):
        raise ValueError("column ids must be integers")
    return pd.DataFrame(
        values,
        index=pd.Index([int(i) for i in index]),
        columns=[int(c) for c in columns],
        dtype=object,
    )


def to_text_frame(df: pd.DataFrame) -> pd.DataFrame:
    """Every cell as ``str``; missing cells become ``""``."""
    cells = [
        ["" if pd.isna(v) else str(v) for v in row]
        for row in df.itertuples(index=False, name=None)
    ]
    return pd.DataFrame(
        cells, index=df.index, columns=df.columns, dtype=object
    )


class DataSource(ABC):
    """The imported participants' data and its column names."""

    kind: ClassVar[str]

    def __init__(
        self,
        imported_data: pd.DataFrame,
        column_naming: dict[int, str | None],
    ):
        """Bind a frame and the names of its columns (same keys, in order)."""
        self._data = imported_data
        self.column_naming: dict[int, str | None] = dict(column_naming)
        #: Bumped on every change to the frame or its naming; keys the
        #: mapped-data cache. Not persisted.
        self.data_version = 0
        self._token: tuple[int, str] | None = None

    @property
    @abstractmethod
    def title(self) -> str:
        """A short label identifying the data."""

    @property
    def imported_data(self) -> pd.DataFrame:
        """The imported participants' data."""
        return self._data

    def set_data(
        self,
        imported_data: pd.DataFrame,
        column_naming: dict[int, str | None] | None = None,
    ) -> None:
        """Replace the frame (and optionally the naming)."""
        self._data = imported_data
        if column_naming is not None:
            self.column_naming = dict(column_naming)
        self.data_version += 1

    def rename_column(self, col_id: int, name: str | None) -> None:
        """Set a column's display name (empty means "unnamed")."""
        if col_id not in self.column_naming:
            raise NotFoundError(f"There is no column with id {col_id}.")
        self.column_naming[col_id] = name or None
        self.data_version += 1

    def disable_column(self, col_id: int) -> None:
        """Drop a column from the project (its id is never reused)."""
        if col_id not in self.column_naming:
            raise NotFoundError(f"There is no column with id {col_id}.")
        del self.column_naming[col_id]
        self._data = self._data.drop(columns=col_id)
        self.data_version += 1

    def token(self) -> str:
        """A content fingerprint: changes iff the data or naming changes.

        Clients key cached windows by it. It includes a hash of the actual
        cells, so two different files can never share a token.
        """
        if self._token is None or self._token[0] != self.data_version:
            df = self._data
            cells = pd.util.hash_pandas_object(df, index=True).values
            self._token = (
                self.data_version,
                data_token(
                    self.kind,
                    self.title,
                    self.column_naming,
                    list(df.columns),
                    len(df),
                    cells.tobytes(),
                ),
            )
        return self._token[1]

    # -- persistence ------------------------------------------------------

    def _base_dict(self) -> dict[str, Any]:
        return {
            "kind": self.kind,
            "column_naming": dump_int_keys(self.column_naming),
            "data": frame_to_dict(self._data),
        }

    @abstractmethod
    def to_dict(self) -> dict[str, Any]:
        """Return plain data for the project file."""

    @classmethod
    @abstractmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """Rebuild from `to_dict()` data."""

    @staticmethod
    def _load_common(
        data: dict[str, Any],
    ) -> tuple[pd.DataFrame, dict[int, str | None]]:
        naming = load_int_keys(data["column_naming"])
        frame = frame_from_dict(data["data"])
        if list(naming) != list(frame.columns):
            raise ValueError("column naming does not match the data columns")
        return frame, naming


def source_from_dict(data: dict[str, Any]) -> DataSource:
    """Rebuild whichever kind of source `data` describes."""
    from groupselect_engine.model.example_source import ExampleDataSource
    from groupselect_engine.model.file_source import FileDataSource

    kinds = {c.kind: c for c in (FileDataSource, ExampleDataSource)}
    try:
        cls = kinds[data["kind"]]
    except KeyError:
        raise ValueError(f"unknown data source kind {data.get('kind')!r}")
    return cls.from_dict(data)
