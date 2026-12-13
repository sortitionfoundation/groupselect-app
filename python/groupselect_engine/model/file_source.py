"""Participants' data imported from a user's file (bytes, in memory)."""

from typing import Any, Self

import datahandling
from datahandling import DataSource as RawFile
from datahandling import FileConfig, FileType

from groupselect_engine.model.data_source import (
    DataSource,
    to_text_frame,
)


class FileDataSource(DataSource):
    """Data read from a CSV/XLSX file, as configured in the import dialog.

    Only the *parsed* values are persisted; the original bytes live on this
    object for the session (`raw`) so "Update import" can re-read, and are
    gone after the project is reopened.
    """

    kind = "file"

    def __init__(
        self,
        filename: str,
        file_type: FileType,
        config: FileConfig,
        column_naming: dict[int, str | None],
        imported_data,
        raw: RawFile | None = None,
    ):
        """Bind an already imported frame to its origin."""
        super().__init__(imported_data, column_naming)
        self.filename = filename
        self.file_type = file_type
        self.config = config
        self.raw = raw

    @property
    def title(self) -> str:
        """The file's name without any directory."""
        stub = datahandling.DataSource(self.filename, b"", self.file_type)
        return stub.title

    @classmethod
    def from_import(
        cls,
        raw: RawFile,
        config: FileConfig,
        column_naming: dict[int, str | None],
    ) -> Self:
        """Import `raw` with the chosen rows, sheet and columns."""
        naming = dict(sorted(column_naming.items()))
        frame = _import(raw, config, naming)
        return cls(
            raw.name, raw.file_type, config, naming, frame, raw=raw
        )

    def reload(self, raw: RawFile) -> None:
        """Re-import from (a newer version of) the file, same settings."""
        frame = _import(raw, self.config, self.column_naming)
        self.raw = raw
        self.filename = raw.name
        self.set_data(frame)

    def to_dict(self) -> dict[str, Any]:
        """Return plain data for the project file."""
        return {
            **self._base_dict(),
            "filename": self.filename,
            "file_type": self.file_type.value,
            "config": self.config.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """Rebuild from `to_dict()` data (without the original bytes)."""
        frame, naming = cls._load_common(data)
        return cls(
            filename=data["filename"],
            file_type=FileType(data["file_type"]),
            config=FileConfig.from_dict(data["config"]),
            column_naming=naming,
            imported_data=frame,
        )


def _import(raw: RawFile, config: FileConfig, naming: dict[int, str | None]):
    try:
        frame = datahandling.read(
            raw, config, rows=True, columns=list(naming)
        )
    except datahandling.EmptyDataError as ex:
        raise datahandling.ReadError(
            "The chosen rows contain no participants."
        ) from ex
    return to_text_frame(frame)
