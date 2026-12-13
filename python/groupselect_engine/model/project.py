"""The project: participants' data, term mappings, field usage, results."""

from typing import Any, Self

import pandas as pd
from datahandling import excel_col_name

from base_app.errors import NotFoundError
from base_app.project.base import BaseProject, Migration
from base_app.project.file import ProjectMigrationError
from base_app.project.keys import dump_int_keys, load_int_keys
from groupselect_engine.compute.mapped import (
    Terms,
    map_terms,
    sync_terms,
    terms_fingerprint,
)
from groupselect_engine.model.data_source import (
    DataSource,
    source_from_dict,
)
from groupselect_engine.model.export_settings import GSExportSettings
from groupselect_engine.model.field_mode import (
    DISPLAY_MODES,
    GSAppFieldMode,
)
from groupselect_engine.model.settings import (
    default_settings,
    normalise_settings,
    validate_pareto,
    validate_setting,
)
from groupselect_engine.model.setup import GSSetup, next_unique_name


def _v1_refused(_data: dict[str, Any]) -> dict[str, Any]:
    raise ProjectMigrationError(
        "This project was saved by the desktop version of GroupSelect. "
        "Projects from that version cannot be opened here; please open it "
        "there and export the data, then import it again."
    )


class GSProject(BaseProject):
    """The serialisable state of a GroupSelect project."""

    #: Schema 1 was the jsonpickle format of the Qt app (no reader).
    SCHEMA_VERSION = 2
    FILE_EXTENSION = ".gspr"

    @classmethod
    def migrations(cls) -> dict[int, Migration]:
        """Version 1 files (the old desktop app's) get a friendly refusal."""
        return {1: _v1_refused}

    def __init__(
        self,
        source: DataSource | None = None,
        terms: Terms | None = None,
        fields_usage: dict[GSAppFieldMode, list[int]] | None = None,
        manuals: dict[int, int] | None = None,
        settings: dict[str, Any] | None = None,
        setups: list[GSSetup] | None = None,
        selected_setup: int | None = None,
        selected_allocation: int | None = None,
        export_settings: GSExportSettings | None = None,
        next_id: int = 1,
    ):
        """Initialise the project, defaulting anything not provided."""
        self.source = source
        #: col id -> [(term found, term used)], only for fields with terms.
        self.terms: Terms = terms or {}
        self.fields_usage = fields_usage or {m: [] for m in GSAppFieldMode}
        #: participant index LABEL (1-based row number) -> 0-based group.
        self.manuals: dict[int, int] = manuals or {}
        self.settings = (
            normalise_settings(settings) if settings else default_settings()
        )
        self.setups: list[GSSetup] = setups or []
        #: Stable ids (not list positions) of what the Results tab shows.
        self.selected_setup = selected_setup
        self.selected_allocation = selected_allocation
        self.export_settings = export_settings
        self._next_id = next_id
        self._mapped: tuple[tuple, pd.DataFrame] | None = None

    # -- data ---------------------------------------------------------------

    @property
    def has_data(self) -> bool:
        """Whether participants' data has been imported."""
        return self.source is not None

    @property
    def pdata(self) -> pd.DataFrame | None:
        """The raw imported participants' data, or None."""
        return self.source.imported_data if self.source else None

    @property
    def pdata_mapped(self) -> pd.DataFrame | None:
        """The data with terms applied.

        Cached on ``(data version, terms)``, so it cannot go stale however
        the data or the terms were changed -- no call site has to remember
        to invalidate it (term edits used to forget).
        """
        if self.source is None:
            return None
        key = (
            self.source.data_version,
            id(self.source),
            terms_fingerprint(self.terms),
        )
        if self._mapped is None or self._mapped[0] != key:
            self._mapped = (key, map_terms(self.pdata, self.terms))
        return self._mapped[1]

    @property
    def column_naming(self) -> dict[int, str | None]:
        """Column id -> chosen name (``None`` if unnamed), in column order."""
        return self.source.column_naming if self.source else {}

    def column_name(self, col_id: int) -> str:
        """The display name of a column: its name, else its letters."""
        return self.column_naming.get(col_id) or excel_col_name(col_id)

    def require_data(self) -> pd.DataFrame:
        """Return the raw data or raise `UserError`-style `NotFoundError`."""
        if self.source is None:
            raise NotFoundError("No participants' data has been imported.")
        return self.pdata

    def fields_display(self) -> list[int]:
        """Field ids shown in stats/exports: Keep, Diversify, Cluster."""
        return [
            field_id
            for mode, field_ids in self.fields_usage.items()
            if mode in DISPLAY_MODES
            for field_id in field_ids
        ]

    def label_fields(self) -> list[int]:
        """Field ids used to label participants."""
        return list(self.fields_usage[GSAppFieldMode.Label])

    # -- consistency after the data changed ---------------------------------

    def reconcile(self) -> None:
        """Bring everything that refers to columns/rows in line with data.

        Called after every import, reload, rename or column removal.
        """
        self.reconcile_fields_usage()
        self.reconcile_terms()
        self.prune_manuals()

    def reconcile_fields_usage(self) -> None:
        """Prune all five lists, *then* let Ignore claim the unclaimed.

        (The old app pruned each list after Ignore had already claimed, so
        a column could sit unclaimed for one refresh.)
        """
        known = set(self.column_naming)
        for mode in GSAppFieldMode:
            seen: set[int] = set()
            kept = []
            for field_id in self.fields_usage[mode]:
                if field_id in known and field_id not in seen:
                    seen.add(field_id)
                    kept.append(field_id)
            self.fields_usage[mode] = kept
        claimed = {f for ids in self.fields_usage.values() for f in ids}
        for field_id in self.column_naming:
            if field_id not in claimed:
                self.fields_usage[GSAppFieldMode.Ignore].append(field_id)

    def reconcile_terms(self) -> None:
        """Drop terms of vanished columns; sync the rest with the data."""
        pdata = self.pdata
        for col_id in list(self.terms):
            if pdata is None or col_id not in pdata:
                del self.terms[col_id]
            else:
                self.terms[col_id] = sync_terms(
                    pdata[col_id].tolist(), self.terms[col_id]
                )

    def prune_manuals(self) -> None:
        """Forget manual assignments of participants no longer present."""
        pdata = self.pdata
        labels = set(pdata.index) if pdata is not None else set()
        self.manuals = {
            label: group
            for label, group in self.manuals.items()
            if label in labels
        }

    # -- results ------------------------------------------------------------

    def next_id(self) -> int:
        """Return a fresh, project-unique id for a setup or allocation."""
        id_ = self._next_id
        self._next_id += 1
        return id_

    def next_setup_name(self) -> str:
        """Return the next default "Setup #" name, unique in the project."""
        return next_unique_name("Setup", [s.name for s in self.setups])

    def setup_index(self, setup_id: int) -> int:
        """Position of a setup; `NotFoundError` if it no longer exists."""
        for i, setup in enumerate(self.setups):
            if setup.setup_id == setup_id:
                return i
        raise NotFoundError(f"There is no setup with id {setup_id}.")

    def get_setup(self, setup_id: int) -> GSSetup:
        """A setup by id; `NotFoundError` if it no longer exists."""
        return self.setups[self.setup_index(setup_id)]

    # -- persistence --------------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        """Return the project as plain data (``str`` keys only).

        The mapped-data cache is deliberately not part of it.
        """
        settings = dict(self.settings)
        settings["pareto_probs"] = dump_int_keys(settings["pareto_probs"])
        return {
            "source": self.source.to_dict() if self.source else None,
            "terms": dump_int_keys(
                self.terms, lambda pairs: [list(p) for p in pairs]
            ),
            "fields_usage": {
                mode.name: list(ids)
                for mode, ids in self.fields_usage.items()
            },
            "manuals": dump_int_keys(self.manuals),
            "settings": settings,
            "setups": [s.to_dict() for s in self.setups],
            "selected_setup": self.selected_setup,
            "selected_allocation": self.selected_allocation,
            "export_settings": (
                self.export_settings.to_dict()
                if self.export_settings
                else None
            ),
            "next_id": self._next_id,
        }

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> Self:
        """Rebuild from `to_dict()` data, rejecting inconsistent files."""
        source = source_from_dict(data["source"]) if data["source"] else None
        naming = source.column_naming if source else {}

        usage_raw = data["fields_usage"]
        unknown = set(usage_raw) - set(GSAppFieldMode.__members__)
        if unknown:
            raise ValueError(f"unknown field usage mode(s) {sorted(unknown)}")
        fields_usage = {
            mode: [int(i) for i in usage_raw.get(mode.name, [])]
            for mode in GSAppFieldMode
        }
        for ids in fields_usage.values():
            if any(i not in naming for i in ids):
                raise ValueError("field usage refers to an unknown column")

        terms = load_int_keys(
            data["terms"],
            lambda pairs: [(str(f), str(u)) for f, u in pairs],
        )
        if any(col not in naming for col in terms):
            raise ValueError("terms refer to an unknown column")

        settings = dict(data["settings"])
        settings["pareto_probs"] = {
            k: validate_pareto(f"pareto_probs.{k}", v)
            for k, v in load_int_keys(settings["pareto_probs"]).items()
        }
        for key, value in settings.items():
            if key != "pareto_probs":
                settings[key] = validate_setting(key, value)

        manuals = load_int_keys(data["manuals"], int)
        setups = [GSSetup.from_dict(s) for s in data["setups"]]
        n_rows = len(source.imported_data) if source else 0
        for setup in setups:
            for allocation in setup.allocations:
                positions = [p for g in allocation.groups for p in g]
                if any(not 0 <= p < n_rows for p in positions):
                    raise ValueError(
                        "a group refers to a participant that does not exist"
                    )

        setup_ids = {s.setup_id for s in setups}
        selected_setup = data["selected_setup"]
        selected_allocation = data["selected_allocation"]
        if selected_setup not in setup_ids:
            selected_setup = selected_allocation = None
        elif selected_allocation is not None and selected_allocation not in {
            a.allocation_id
            for s in setups
            if s.setup_id == selected_setup
            for a in s.allocations
        }:
            selected_allocation = None

        export = data["export_settings"]
        return cls(
            source=source,
            terms=terms,
            fields_usage=fields_usage,
            manuals=manuals,
            settings=settings,
            setups=setups,
            selected_setup=selected_setup,
            selected_allocation=selected_allocation,
            export_settings=(
                GSExportSettings.from_dict(export) if export else None
            ),
            next_id=int(data["next_id"]),
        )

    def __eq__(self, other: object) -> bool:
        """Structural equality (used by the round-trip property test)."""
        if not isinstance(other, GSProject):
            return NotImplemented
        if (self.source is None) != (other.source is None):
            return False
        if self.source is not None and not (
            self.source.kind == other.source.kind
            and self.source.column_naming == other.source.column_naming
            and self.source.imported_data.equals(other.source.imported_data)
            and self.source.to_dict()
            == other.source.to_dict()
        ):
            return False
        return (
            self.terms == other.terms
            and self.fields_usage == other.fields_usage
            and self.manuals == other.manuals
            and self.settings == other.settings
            and self.setups == other.setups
            and self.selected_setup == other.selected_setup
            and self.selected_allocation == other.selected_allocation
            and self.export_settings == other.export_settings
            and self._next_id == other._next_id
        )
