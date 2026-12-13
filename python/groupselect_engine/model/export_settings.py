"""Persisted "Export as.../Export" configuration and component selection."""

from typing import Any

from base_app.project.keys import dump_int_keys, load_int_keys

FORMATS = ("xlsx", "csv")


class GSExportSelection:
    """Which components are included in an export.

    `all_results=True` means every setup and allocation -- present *and*
    any added later -- is included. Otherwise `setups` maps each included
    setup's ``setup_id`` to one of:

    * ``"all"``: that setup's summary plus every allocation, present and
      future;
    * ``"summary_only"``: just that setup's summary (CSV can only hold one
      table);
    * a ``set`` of ``allocation_id``s: exactly those allocations.

    A setup not in `setups` (and not covered by `all_results`) is excluded.
    """

    def __init__(
        self,
        raw_data: bool = False,
        mapped_data: bool = False,
        terminology: bool = False,
        all_results: bool = False,
        setups: None | dict[int, str | set[int]] = None,
    ):
        """Initialise the selection, defaulting to nothing selected."""
        self.raw_data = raw_data
        self.mapped_data = mapped_data
        self.terminology = terminology
        self.all_results = all_results
        self.setups: dict[int, str | set[int]] = setups or {}

    def is_empty(self) -> bool:
        """Return whether nothing at all is selected."""
        return not (
            self.raw_data
            or self.mapped_data
            or self.terminology
            or self.all_results
            or self.setups
        )

    def __eq__(self, other: object) -> bool:
        """Structural equality."""
        return isinstance(other, GSExportSelection) and (
            self.to_dict() == other.to_dict()
        )

    def to_dict(self) -> dict[str, Any]:
        """Return plain data; id sets become sorted lists."""
        return {
            "raw_data": self.raw_data,
            "mapped_data": self.mapped_data,
            "terminology": self.terminology,
            "all_results": self.all_results,
            "setups": dump_int_keys(
                self.setups,
                lambda v: v if isinstance(v, str) else sorted(v),
            ),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GSExportSelection":
        """Rebuild from `to_dict()` data (or from an RPC payload)."""

        def load(value: Any) -> str | set[int]:
            if value in ("all", "summary_only"):
                return value
            if isinstance(value, list) and all(
                isinstance(i, int) and not isinstance(i, bool)
                for i in value
            ):
                return set(value)
            raise ValueError(f"invalid setup selection {value!r}")

        return cls(
            raw_data=bool(data.get("raw_data", False)),
            mapped_data=bool(data.get("mapped_data", False)),
            terminology=bool(data.get("terminology", False)),
            all_results=bool(data.get("all_results", False)),
            setups=load_int_keys(data.get("setups", {}), load),
        )


class GSExportSettings:
    """A full "Export as..." configuration, minus any file path.

    What persists for "repeat last export" is format, CSV options and the
    selection; the file name is suggested afresh each time.
    """

    def __init__(
        self,
        file_format: str,
        csv_sep: str = ";",
        csv_quote: str = '"',
        selection: None | GSExportSelection = None,
    ):
        """Initialise the settings, defaulting the selection if not given."""
        self.file_format = file_format
        self.csv_sep = csv_sep
        self.csv_quote = csv_quote
        self.selection = selection or GSExportSelection()

    def __eq__(self, other: object) -> bool:
        """Structural equality."""
        return isinstance(other, GSExportSettings) and (
            self.to_dict() == other.to_dict()
        )

    def to_dict(self) -> dict[str, Any]:
        """Return plain data."""
        return {
            "format": self.file_format,
            "csv_sep": self.csv_sep,
            "csv_quote": self.csv_quote,
            "selection": self.selection.to_dict(),
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "GSExportSettings":
        """Rebuild from `to_dict()` data."""
        if data["format"] not in FORMATS:
            raise ValueError(f"unknown export format {data['format']!r}")
        for key in ("csv_sep", "csv_quote"):
            if not isinstance(data[key], str) or len(data[key]) != 1:
                raise ValueError(f"{key} must be a single character")
        return cls(
            data["format"],
            data["csv_sep"],
            data["csv_quote"],
            GSExportSelection.from_dict(data["selection"]),
        )
