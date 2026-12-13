"""Generate the golden files that pin the CURRENT (Qt) GroupSelect app.

Phase 1 of the rewrite plan. Every later phase must reproduce these files
byte-for-byte, except where a listed bug fix changes behaviour.

Run it against the read-only reference checkout (Python 3.11 environment):

    cd /workspace/groupselect-app-ref
    QT_QPA_PLATFORM=offscreen PYTHONDONTWRITEBYTECODE=1 \\
        uv run python /workspace/groupselect-app/tests/golden/generate_goldens.py

Two modes:

* default: read ``fixture.json`` (committed), build the project from it, and
  (re)write every output golden. Fully deterministic: no allocation
  algorithm is run, so the goldens do not depend on the numerics of the
  algorithm library.
* ``--regenerate-fixture``: additionally run ``allocate_pandas`` to create a
  fresh ``fixture.json`` first. Only needed if the fixture design changes.

``--check`` writes nothing and exits non-zero if any golden would change.

The goldens were produced from this exact reference commit; the script
refuses to run against any other.
"""

import argparse
import copy
import hashlib
import io
import json
import os
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
REF_ROOT = Path(os.environ.get("GS_REF_ROOT", HERE.parents[2] / "groupselect-app-ref")).resolve()

# Commit of groupselect-app-ref that produced the committed goldens
# (`git -C ../groupselect-app-ref rev-parse HEAD`).
REF_COMMIT = "1123148d6f84a95c70097f117bce3e36cfd826cb"
# groupselect-lib v0.4.0, as pinned by the reference checkout.
LIB_COMMIT = "c9ac5d9185aa3a6ae30040f17aed522958e6b192"

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, str(REF_ROOT / "app"))

import numpy as np  # noqa: E402
import pandas as pd  # noqa: E402
from PySide6 import QtCore  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

import datahandling  # noqa: E402
import groupselect  # noqa: E402
from groupselect import Algorithm, AllocationEnsemble, allocate_pandas  # noqa: E402
from groupselect.allocation import Allocation, ParticipantGroup  # noqa: E402
from groupselect.examples import DATA_DIR  # noqa: E402

import exporting.GSExportContent as gsec  # noqa: E402
from exampledata.ExampleDataHandle import (  # noqa: E402
    PredefinedExampleDataHandle,
    SyntheticExampleDataHandle,
)
from GSAppFieldMode import GSAppFieldMode, map_field_modes  # noqa: E402
from GSExportSettings import GSExportSelection, GSExportSettings  # noqa: E402
from GSProject import (  # noqa: E402
    ALGORITHM_SETTINGS,
    GSProject,
    settings_template,
)
from GSSetup import GSSetup, next_unique_name  # noqa: E402
from models.GSResultsTableModel import GSResultsTableModel  # noqa: E402
from models.GSSetupSummaryTableModel import GSSetupSummaryTableModel  # noqa: E402

DISPLAY = QtCore.Qt.ItemDataRole.DisplayRole
TOOLTIP = QtCore.Qt.ItemDataRole.ToolTipRole

# ---------------------------------------------------------------------------
# Fixture
# ---------------------------------------------------------------------------

# default.csv columns: 0 name, 1 dietary reqs, 2 gender, 3 age, 4 education,
# 5 ethnicity, 6 region, 7 photo consent, 8 audio consent.
FIELDS_USAGE = {
    "Ignore": [6, 7, 8],
    "Keep": [1],
    "Label": [0],
    "Diversify": [2, 3, 4],
    "Cluster": [5],
}
# Covers every distinct value of the column (an uncovered value would map to
# NaN -- see the "partial terms" golden for that quirk).
TERMS = {
    "2": [["Female", "Woman"], ["Male", "Man"], ["Other", "Other"]],
    "5": [
        ["BAME", "BAME"],
        ["White", "White"],
        ["black and minority ethnic", "BAME"],
        ["w", "White"],
    ],
}
# (setup name, [(algorithm, n_allocations, n_part_per_group, seed), ...]).
# Setup 1 mixes group sizes on purpose (the last batch is 10 per group).
SETUP_RUNS = [
    ("HERMES+Legacy", [("HERMES", 3, 8, 0), ("Legacy", 1, 10, 0)]),
    ("DREAM", [("DREAM", 2, 8, 0)]),
]
PARETO_PROBS = {2: 0.5, 3: 0.25, 4: 0.1}


def _fields_usage(project_usage):
    return {
        GSAppFieldMode[name]: list(ids) for name, ids in project_usage.items()
    }


def _new_project(fixture_like=None) -> GSProject:
    """A project with the default example data, fields and terms applied."""
    project = GSProject(
        data_handle=PredefinedExampleDataHandle(DATA_DIR / "default.csv")
    )
    project.fields_usage = _fields_usage(FIELDS_USAGE)
    project.terms = {
        int(k): [tuple(t) for t in v] for k, v in TERMS.items()
    }
    return project


def _run_allocation(project, algorithm_name, n_alloc, n_ppg, seed, manuals=None):
    """Mirror GSGenerateSettingsGroup._button_clicked's allocate call."""
    algorithm = Algorithm[algorithm_name]
    project.settings["algorithm"] = algorithm_name
    project.settings["seed"] = seed
    project.settings["pareto_probs"] = dict(PARETO_PROBS)
    fields = {
        field_id: map_field_modes(usage)
        for usage, field_ids in project.fields_usage.items()
        for field_id in field_ids
    }
    settings = {
        k: v
        for k, v in project.settings.items()
        if k not in ["n_part_per_group", "n_allocations"]
    }
    if algorithm == Algorithm.HERMES:
        settings["pareto_probs"] = {
            k: v
            for k, v in settings["pareto_probs"].items()
            if k in project.fields_usage[GSAppFieldMode.Diversify]
        }
    _, _, result = allocate_pandas(
        participants=project.pdata_mapped,
        fields=fields,
        n_part_per_group=n_alloc * [n_ppg],
        manuals=manuals if manuals is not None else project.manuals,
        settings=settings,
        return_full=True,
        algorithm=algorithm,
    )
    return result


def regenerate_fixture() -> dict:
    project = _new_project()
    setups = []
    for setup_name, runs in SETUP_RUNS:
        setup = GSSetup(setup_name, project.next_id())
        for algorithm_name, n_alloc, n_ppg, seed in runs:
            result = _run_allocation(project, algorithm_name, n_alloc, n_ppg, seed)
            setup.add_allocations(result.ensemble, project.next_id)
        project.setups.append(setup)
        setups.append(
            {
                "name": setup.name,
                "setup_id": setup.setup_id,
                "allocation_names": list(setup.allocation_names),
                "allocation_ids": list(setup.allocation_ids),
                "ensemble": [
                    [[int(p) for p in group] for group in allocation]
                    for allocation in setup.ensemble
                ],
            }
        )
    return {
        "note": (
            "Inputs for the golden files: the example dataset is "
            "groupselect's default.csv (via PredefinedExampleDataHandle); "
            "the ensembles below are the stored OUTPUT of allocate_pandas, "
            "so the goldens never depend on re-running the algorithm."
        ),
        "dataset": "default.csv",
        "fields_usage": FIELDS_USAGE,
        "terms": TERMS,
        "settings": {"n_part_per_group": 8, "n_allocations": 3, "pareto_probs": {str(k): v for k, v in PARETO_PROBS.items()}},
        "runs": [
            {"setup": n, "runs": [list(r) for r in rs]} for n, rs in SETUP_RUNS
        ],
        "setups": setups,
        "next_id": project._next_id,
    }


def project_from_fixture(fixture: dict) -> GSProject:
    project = _new_project()
    project.settings["pareto_probs"] = {
        int(k): v for k, v in fixture["settings"]["pareto_probs"].items()
    }
    for s in fixture["setups"]:
        ensemble = AllocationEnsemble(
            Allocation(ParticipantGroup(g) for g in allocation)
            for allocation in s["ensemble"]
        )
        project.setups.append(
            GSSetup(
                s["name"],
                s["setup_id"],
                ensemble,
                list(s["allocation_names"]),
                list(s["allocation_ids"]),
            )
        )
    project._next_id = fixture["next_id"]
    return project


# ---------------------------------------------------------------------------
# Serialisation helpers
# ---------------------------------------------------------------------------


def _py(v):
    """numpy/pandas scalars -> plain JSON-able python."""
    if v is None:
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if np.isnan(v) else float(v)
    if isinstance(v, (np.bool_,)):
        return bool(v)
    if isinstance(v, (list, tuple)):
        return [_py(x) for x in v]
    if isinstance(v, set):
        return sorted(_py(x) for x in v)
    return v


def df_json(df: pd.DataFrame) -> dict:
    return {
        "index": [_py(i) for i in df.index],
        "columns": [_py(c) for c in df.columns],
        "data": [
            [None if (not isinstance(v, (list, tuple)) and pd.isna(v)) else _py(v) for v in row]
            for row in df.itertuples(index=False, name=None)
        ],
    }


def df_fingerprint(df: pd.DataFrame) -> str:
    blob = json.dumps(df_json(df), ensure_ascii=False, sort_keys=False)
    return hashlib.sha256(blob.encode()).hexdigest()


def dump(obj) -> str:
    return json.dumps(obj, indent=1, ensure_ascii=False, sort_keys=False) + "\n"


# ---------------------------------------------------------------------------
# Sections
# ---------------------------------------------------------------------------


def section_meta() -> dict:
    return {
        "reference_commit": REF_COMMIT,
        "groupselect_lib_commit": LIB_COMMIT,
        "python": "3.11",
        "versions": {
            "pandas": pd.__version__,
            "numpy": np.__version__,
            "groupselect": getattr(groupselect, "__version__", "0.4.0"),
        },
        "how": "see generate_goldens.py docstring",
    }


def section_dataframes(project) -> dict:
    partial = _new_project()
    # No entry for "Other": Series.map turns every unlisted value into NaN.
    partial.terms = {2: [("Female", "Woman"), ("Male", "Man")]}
    partial_mapped = partial.pdata_mapped
    return {
        "fields_display": project.fields_display(),
        "column_naming": {str(k): v for k, v in project.data_handle.column_naming.items()},
        "raw": df_json(gsec.build_raw_dataframe(project)),
        "mapped": df_json(gsec.build_mapped_dataframe(project)),
        "terminology": df_json(gsec.build_terminology_dataframe(project)),
        "partial_terms_quirk": {
            "terms": {"2": [["Female", "Woman"], ["Male", "Man"]]},
            "mapped_column_2": [_py(v) for v in partial_mapped[2]],
            "n_nan": int(partial_mapped[2].isna().sum()),
            "stats_lines_column_2": gsec._field_stats_lines(
                partial,
                partial_mapped,
                lambda fid: partial_mapped[fid],
                avg_size=8,
                total=len(partial_mapped),
            )[0:1],
        },
    }


def section_allocation_frames(project) -> dict:
    out = {}
    for s_idx, setup in enumerate(project.setups):
        for a_idx, a_id in enumerate(setup.allocation_ids):
            key = f"{setup.name} / {setup.allocation_names[a_idx]}"
            out[key] = df_json(gsec.build_allocation_dataframe(project, setup, a_idx))
    return out


def section_setup_summaries(project) -> dict:
    return {
        setup.name: df_json(gsec.build_setup_summary_dataframe(project, setup))
        for setup in project.setups
    }


def section_components(project) -> dict:
    s1, s2 = project.setups
    cases = {
        "empty": GSExportSelection(),
        "raw_mapped_terminology": GSExportSelection(raw_data=True, mapped_data=True, terminology=True),
        "all_results": GSExportSelection(all_results=True),
        "all_results_and_raw": GSExportSelection(raw_data=True, all_results=True),
        "setup1_all": GSExportSelection(setups={s1.setup_id: "all"}),
        "setup2_summary_only": GSExportSelection(setups={s2.setup_id: "summary_only"}),
        "setup1_two_allocations": GSExportSelection(
            setups={s1.setup_id: {s1.allocation_ids[0], s1.allocation_ids[2]}}
        ),
        "setup1_all_setup2_summary_only": GSExportSelection(
            setups={s1.setup_id: "all", s2.setup_id: "summary_only"}
        ),
        "missing_setup": GSExportSelection(setups={999: "all"}),
        "missing_allocation_in_set": GSExportSelection(
            setups={s1.setup_id: {s1.allocation_ids[1], 999}}
        ),
        "allocation_set_unordered_ids": GSExportSelection(
            setups={s2.setup_id: set(reversed(s2.allocation_ids))}
        ),
        "all_results_beats_setups_dict": GSExportSelection(
            all_results=True, setups={s1.setup_id: "summary_only"}
        ),
    }
    out = {}
    for name, selection in cases.items():
        comps = gsec.resolve_components(project, selection)
        out[name] = [
            {"sheet": n, "shape": list(df.shape), "sha256": df_fingerprint(df)}
            for n, df in comps
        ]
    # Setup without any allocation: no summary, nothing else.
    empty_setup_project = project_from_fixture(_FIXTURE)
    empty_setup_project.setups.append(GSSetup("Empty", 500))
    out["setup_without_allocations"] = [
        n
        for n, _ in gsec.resolve_components(
            empty_setup_project, GSExportSelection(setups={500: "all"})
        )
    ]
    # Sheet name sanitising/deduplication.
    used: set = set()
    out["sheet_names"] = {
        "sanitize": {
            raw: gsec._sanitize_sheet_name(raw)
            for raw in ["a:b", "x/y\\z?*[]", "  padded ", ":::", "", "Setup 1 - Summary"]
        },
        "unique_sequence": [
            gsec._unique_sheet_name(n, used)
            for n in [
                "Setup 1 - Summary",
                "Setup 1 - Summary",
                "Setup 1 - Summary",
                "A" * 40,
                "A" * 40,
                "A" * 31,
            ]
        ],
    }
    return out


def section_stats_blocks(project) -> dict:
    """`_field_stats_lines` (export) and `_combined_block` (summary model)."""
    pdata_mapped = project.pdata_mapped
    setup = project.setups[0]
    allocation = setup.ensemble[0]
    p_all = np.concatenate(allocation)
    group = allocation[0]
    n_total = len(pdata_mapped)

    summary_model = GSSetupSummaryTableModel()
    summary_model.updated_project(project)

    def get_all(fid):
        return pdata_mapped[fid]

    def get_alloc(fid):
        return pdata_mapped[fid].iloc[p_all]

    def get_group(fid):
        return pdata_mapped[fid].iloc[group]

    def get_empty(fid):
        return pdata_mapped[fid].iloc[[]]

    cases = {
        "population_percent": (get_all, 8.0, n_total, True),
        "population_plain": (get_all, 8.0, n_total, False),
        "allocation_plain": (get_alloc, len(p_all) / len(allocation), len(p_all), False),
        "allocation_percent": (get_alloc, len(p_all) / len(allocation), len(p_all), True),
        "group_plain": (get_group, len(group), len(group), False),
        "empty_subset_plain_total_0": (get_empty, 0.0, 0, False),
    }
    out = {}
    for name, (getter, avg, total, pct) in cases.items():
        lines = gsec._field_stats_lines(project, pdata_mapped, getter, avg, total, show_percent=pct)
        block = summary_model._combined_block(
            "Header", total, getter, avg, "Subheader:", show_percent=pct
        )
        out[name] = {
            "field_stats_lines": lines,
            "combined_block": block,
            # The two implementations agree apart from their own framing.
            "combined_block_body_equals_joined_lines": block
            == "\n\n".join([f"Header:\n{total}", "Subheader:"] + lines),
        }
    return out


def _qt_app():
    return QApplication.instance() or QApplication([])


def _results_model(project, s_idx, a_idx):
    model = GSResultsTableModel()
    model.updated_project(project)
    model.update_current(s_idx, a_idx)
    return model


def section_results_model(project) -> dict:
    out = {}
    for s_idx, setup in enumerate(project.setups):
        for a_idx in range(len(setup.ensemble)):
            model = _results_model(project, s_idx, a_idx)
            n_rows = model.rowCount(None)
            n_cols = model.columnCount(None)
            n_parts = model.row_count_participants()
            allocation = setup.ensemble[a_idx]
            labels = [
                [model.data(model.index(r, c), DISPLAY) if r < len(allocation[c - 1]) else None for r in range(n_parts)]
                for c in range(1, n_cols)
            ]
            tooltips = [
                model.data(model.index(0, c), TOOLTIP) for c in range(1, n_cols)
            ]
            per_group_stats = [
                model.data(model.index(n_parts + 1, c), DISPLAY) for c in range(1, n_cols)
            ]
            # Qt layout: rows = participants, spare drop row, stats row,
            # diversity row.  NB the per-group block reindexes to show
            # zero-count terms; the overall block and the export do not.
            flags = [
                [int(model.flags(model.index(r, c)).value) for c in range(n_cols)]
                for r in range(n_rows)
            ]
            out[f"{setup.name} / {setup.allocation_names[a_idx]}"] = {
                "rowCount": n_rows,
                "columnCount": n_cols,
                "row_count_participants": n_parts,
                "headers": [model.headerData(c, QtCore.Qt.Orientation.Horizontal, DISPLAY) for c in range(n_cols)],
                "vertical_header_sample": model.headerData(0, QtCore.Qt.Orientation.Vertical, DISPLAY),
                "labels_by_group": labels,
                "tooltip_first_row_by_group": tooltips,
                "overall_stats_block": model.data(model.index(n_parts + 1, 0), DISPLAY),
                "diversity_block": model.data(model.index(n_parts + 2, 0), DISPLAY),
                "per_group_stats_blocks": per_group_stats,
                "flags_matrix": flags,
            }
    # No label field: the participant's 1-based row number is the label.
    no_label = project_from_fixture(_FIXTURE)
    no_label.fields_usage[GSAppFieldMode.Ignore] += no_label.fields_usage[GSAppFieldMode.Label]
    no_label.fields_usage[GSAppFieldMode.Label] = []
    model = _results_model(no_label, 0, 0)
    out["__no_label_field__"] = {
        "first_group_labels": [model.data(model.index(r, 1), DISPLAY) for r in range(len(no_label.setups[0].ensemble[0][0]))],
    }
    return out


def section_summary_model(project) -> dict:
    out = {}
    for s_idx, setup in enumerate(project.setups):
        model = GSSetupSummaryTableModel()
        model.updated_project(project)
        model.update_current(s_idx)
        n_cols = model.columnCount()
        out[setup.name] = {
            "rowCount": model.rowCount(),
            "columnCount": n_cols,
            "horizontal_headers": [model.headerData(c, QtCore.Qt.Orientation.Horizontal, DISPLAY) for c in range(n_cols)],
            "vertical_headers": [model.headerData(r, QtCore.Qt.Orientation.Vertical, DISPLAY) for r in range(2)],
            "cells": [[model.data(model.index(r, c), DISPLAY) for c in range(n_cols)] for r in range(2)],
        }
    # An allocation being selected hides the summary.
    model = GSSetupSummaryTableModel()
    model.updated_project(project)
    project.selected_setup, project.selected_allocation = 0, 1
    out["__allocation_selected__"] = {"rowCount": model.rowCount(), "columnCount": model.columnCount()}
    return out


def _drop(project, s_idx, a_idx, src, dst, via_parent=False):
    """Drag cell `src`=(row, col) onto `dst`=(row, col); model coordinates."""
    model = _results_model(project, s_idx, a_idx)
    allocation = project.setups[s_idx].ensemble[a_idx]
    before = [list(map(int, g)) for g in allocation]
    mime = model.mimeData([model.index(*src)])
    if via_parent:
        ok = model.dropMimeData(mime, QtCore.Qt.DropAction.MoveAction, -1, -1, model.index(*dst))
    else:
        ok = model.dropMimeData(mime, QtCore.Qt.DropAction.MoveAction, dst[0], dst[1], QtCore.QModelIndex())
    after = [list(map(int, g)) for g in allocation]
    return {
        "src_row_col": list(src),
        "dst_row_col": list(dst),
        "via_parent_index": via_parent,
        "returned": ok,
        "moved_participant_position": before[src[1] - 1][src[0]],
        "group_sizes_before": [len(g) for g in before],
        "changed_groups": {
            str(i): {"before": before[i], "after": after[i]}
            for i in range(len(before))
            if before[i] != after[i]
        },
    }


def section_drop_semantics() -> dict:
    """What `GSResultsTableModel.dropMimeData` does: `results.moveParticipant`
    must reproduce this exactly (except the listed same-column fix)."""
    cases = {}

    def fresh():
        return project_from_fixture(_FIXTURE)

    # (row, col) are Qt model coordinates: col 0 is the label column, so
    # group g is column g + 1.
    specs = {
        "cross_group_insert_in_middle": ((0, 1), (2, 3), False),
        "cross_group_onto_spare_row_appends": ((1, 1), (None, 4), False),
        "cross_group_first_row": ((3, 2), (0, 5), False),
        "same_group_move_down_middle (BUG: delete-then-insert)": ((0, 1), (3, 1), False),
        "same_group_move_up": ((4, 1), (1, 1), False),
        "same_group_to_spare_row": ((0, 2), (None, 2), False),
        "via_parent_index": ((0, 1), (2, 3), True),
        "into_shorter_group_spare_row": ((0, 1), (None, 14), False),
    }
    for name, (src, dst, via_parent) in specs.items():
        project = fresh()
        allocation = project.setups[0].ensemble[0]
        # spare row of group c = its current length.
        if dst[0] is None:
            dst = (len(allocation[dst[1] - 1]), dst[1])
        cases[name] = _drop(project, 0, 0, src, dst, via_parent)
    # Unsupported MIME payload is rejected.
    project = fresh()
    model = _results_model(project, 0, 0)
    cases["foreign_mime_rejected"] = {
        "returned": model.dropMimeData(QtCore.QMimeData(), QtCore.Qt.DropAction.MoveAction, 0, 1, QtCore.QModelIndex())
    }
    return cases


def section_naming() -> dict:
    project = project_from_fixture(_FIXTURE)
    return {
        "next_unique_name": {
            "Setup|empty": next_unique_name("Setup", []),
            "Setup|two": next_unique_name("Setup", ["Setup 1", "Setup 2"]),
            "Setup|renamed": next_unique_name("Setup", ["Mine", "Setup 2"]),
            "Setup|taken_3": next_unique_name("Setup", ["Setup 3", "x"]),
            "Setup|gap": next_unique_name("Setup", ["Setup 1", "Setup 3", "Setup 4"]),
            "Round|empty": next_unique_name("Round", []),
            "Round|one_custom": next_unique_name("Round", ["Custom"]),
            "Round|r1_r2": next_unique_name("Round", ["Round 1", "Round 2"]),
            "Round|bump_chain": next_unique_name("Round", ["Round 2", "Round 3", "Round 4"]),
        },
        "project_next_setup_name": project.next_setup_name(),
        "setup_next_allocation_name": [s.next_allocation_name() for s in project.setups],
        "fixture_default_allocation_names": [s.allocation_names for s in project.setups],
        "project_next_id_sequence": [project.next_id() for _ in range(3)],
        "excel_col_name": {
            str(n): datahandling.excel_col_name(n)
            for n in [0, 1, 2, 25, 26, 27, 51, 52, 53, 701, 702, 703, 18277]
        },
        "excel_col_name_errors": {
            repr(v): type(_try(lambda v=v: datahandling.excel_col_name(v))).__name__
            for v in [-1, 1.5, "A"]
        },
    }


def _try(fn):
    try:
        return fn()
    except Exception as ex:  # noqa: BLE001
        return ex


def section_settings() -> dict:
    return {
        "settings_template": settings_template,
        "ALGORITHM_SETTINGS": {a.name: sorted(s) for a, s in ALGORITHM_SETTINGS.items()},
        "FILE_SEP_OPTIONS": datahandling.FILE_SEP_OPTIONS,
        "FILE_QUOTE_OPTIONS (labels are swapped in the old code)": datahandling.FILE_QUOTE_OPTIONS,
    }


def section_manuals_contract() -> dict:
    """Pin the `allocate_pandas` `manuals` contract.

    The UI stores manuals keyed by pandas INDEX LABEL (1-based: DataHandle
    does `df.index += 1`); allocate_pandas validates them as 0-based row
    POSITIONS and the returned ensemble holds positions. Both are demonstrated.
    """
    project = project_from_fixture(_FIXTURE)
    n = len(project.pdata)
    assert list(project.pdata.index[:3]) == [1, 2, 3]

    def attempt(manuals, n_alloc=3):
        try:
            res = _run_allocation(project, "Legacy", n_alloc, 8, 0, manuals=manuals)
        except Exception as ex:  # noqa: BLE001
            return {"error": str(ex)}
        return {"ok": True, "ensemble": res.ensemble}

    bounds = {}
    for key in [-1, 0, 1, n - 1, n]:
        r = attempt({key: 0})
        bounds[str(key)] = r.get("error", "accepted")
    bad_group = attempt({0: 99})

    # What each algorithm (groupselect-lib v0.4.0) actually does with a
    # non-empty `manuals`: DREAM and HERMES crash (TypeError, a library bug);
    # Legacy runs but applies the manuals in SHUFFLED participant coordinates
    # (it shuffles, then passes `manuals` through unchanged), so the requested
    # group is not honoured. Pinned as observed; groupselect-lib is not
    # modified by this rewrite.
    per_algorithm = {}
    for alg in ("Legacy", "DREAM", "HERMES"):
        for manuals in ({0: 0}, {0: 0, 1: 0}):
            key = f"{alg} manuals={manuals}"
            try:
                res = _run_allocation(project, alg, 3, 8, 0, manuals=manuals)
            except Exception as ex:  # noqa: BLE001
                per_algorithm[key] = {"error": type(ex).__name__, "message": str(ex)}
                continue
            per_algorithm[key] = {
                "landing_group_index_per_allocation": [
                    [[i for i, g in enumerate(a) if k in g][0] for k in manuals]
                    for a in res.ensemble
                ],
                "requested_groups": [manuals[k] for k in manuals],
            }
    return {
        "n_participants": n,
        "index_labels_are_1_based": True,
        "key_range_check": bounds,
        "interpretation": (
            "keys are 0-based row POSITIONS; key n (== the last index "
            "LABEL) is rejected and key 0 (label 1) is accepted"
        ),
        "group_id_out_of_range_error": bad_group.get("error"),
        "per_algorithm_observed_behaviour": per_algorithm,
        "label_to_position": "position = index.get_loc(label) = label - 1",
    }


def section_exports(project) -> dict:
    """Byte-level CSV output and readable XLSX content of `export_to_file`."""
    s1 = project.setups[0]
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        csv_cases = {
            "csv_summary_semicolon": ("summary_only", ";", '"', s1.setup_id),
            "csv_summary_comma": ("summary_only", ",", '"', s1.setup_id),
            "csv_summary_tab_apostrophe": ("summary_only", "\t", "'", s1.setup_id),
        }
        for name, (scope, sep, quote, sid) in csv_cases.items():
            path = tmp / f"{name}.csv"
            gsec.export_to_file(
                project,
                GSExportSettings(str(path), "csv", sep, quote, GSExportSelection(setups={sid: scope})),
            )
            out[name] = path.read_bytes().decode("utf-8")
        path = tmp / "csv_allocation.csv"
        gsec.export_to_file(
            project,
            GSExportSettings(
                str(path), "csv", ";", '"', GSExportSelection(setups={s1.setup_id: {s1.allocation_ids[0]}})
            ),
        )
        out["csv_allocation_semicolon"] = path.read_bytes().decode("utf-8")
        path = tmp / "csv_raw.csv"
        gsec.export_to_file(
            project, GSExportSettings(str(path), "csv", ";", '"', GSExportSelection(raw_data=True))
        )
        out["csv_raw_head"] = path.read_bytes().decode("utf-8").splitlines()[:4]
        # CSV uses only the FIRST resolved component.
        path = tmp / "csv_first_only.csv"
        gsec.export_to_file(
            project,
            GSExportSettings(str(path), "csv", ";", '"', GSExportSelection(raw_data=True, mapped_data=True)),
        )
        out["csv_first_component_only_equals_raw"] = (
            path.read_bytes().decode("utf-8") == (tmp / "csv_raw.csv").read_bytes().decode("utf-8")
        )

        path = tmp / "all.xlsx"
        gsec.export_to_file(
            project,
            GSExportSettings(
                str(path), "xlsx", selection=GSExportSelection(raw_data=True, mapped_data=True, terminology=True, all_results=True)
            ),
        )
        sheets = pd.read_excel(path, sheet_name=None, header=None, dtype=object)
        out["xlsx_all"] = {
            name: {"shape": list(df.shape), "sha256": df_fingerprint(df)}
            for name, df in sheets.items()
        }
        out["xlsx_all_sheet_order"] = list(sheets)

    try:
        gsec.export_to_file(
            project, GSExportSettings("/nonexistent", "xlsx", selection=GSExportSelection(setups={999: "all"}))
        )
        out["nothing_to_export_error"] = None
    except Exception as ex:  # noqa: BLE001
        out["nothing_to_export_error"] = {"type": type(ex).__name__, "message": str(ex)}
    return out


def section_example_data() -> dict:
    """Shape of the example-data feature (default / predefined / synthetic)."""
    out = {"predefined": {}}
    for csv in sorted(DATA_DIR.glob("*.csv")):
        h = PredefinedExampleDataHandle(csv)
        out["predefined"][csv.name] = {
            "title": h.title,
            "shape": list(h.imported_data.shape),
            "index_first_last": [int(h.imported_data.index[0]), int(h.imported_data.index[-1])],
            "column_naming": {str(k): v for k, v in h.column_naming.items()},
            "dtypes": sorted({str(t) for t in h.imported_data.dtypes}),
            "first_row": [str(v) for v in h.imported_data.iloc[0]],
        }
    out["synthetic"] = {}
    for n in (20, 40, 60, 80, 100):
        h = SyntheticExampleDataHandle(n)
        out["synthetic"][str(n)] = {
            "title": h.title,
            "shape": list(h.imported_data.shape),
            "column_naming": {str(k): v for k, v in h.column_naming.items()},
            "index_first_last": [int(h.imported_data.index[0]), int(h.imported_data.index[-1])],
            "first_column_first_last": [h.imported_data.iloc[0, 0], h.imported_data.iloc[-1, 0]],
            "values_are_random_not_pinned": True,
        }
    return out


# ---------------------------------------------------------------------------


def build_all(fixture: dict) -> dict[str, str]:
    global _FIXTURE
    _FIXTURE = fixture
    _qt_app()
    project = lambda: project_from_fixture(fixture)  # noqa: E731
    sections = {
        "meta": section_meta(),
        "dataframes": section_dataframes(project()),
        "allocation_frames": section_allocation_frames(project()),
        "setup_summaries": section_setup_summaries(project()),
        "components": section_components(project()),
        "stats_blocks": section_stats_blocks(project()),
        "results_model": section_results_model(project()),
        "summary_model": section_summary_model(project()),
        "drop_semantics": section_drop_semantics(),
        "naming": section_naming(),
        "settings": section_settings(),
        "manuals_contract": section_manuals_contract(),
        "exports": section_exports(project()),
        "example_data": section_example_data(),
    }
    return {f"{name}.json": dump(obj) for name, obj in sections.items()}


_FIXTURE: dict = {}


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--regenerate-fixture", action="store_true")
    ap.add_argument("--check", action="store_true", help="write nothing; fail if goldens differ")
    ap.add_argument("--out", type=Path, default=HERE)
    args = ap.parse_args()

    import subprocess

    head = subprocess.run(
        ["git", "-C", str(REF_ROOT), "rev-parse", "HEAD"], capture_output=True, text=True, check=True
    ).stdout.strip()
    if head != REF_COMMIT:
        print(f"Reference checkout is at {head}, goldens are pinned to {REF_COMMIT}", file=sys.stderr)
        return 2

    fixture_path = HERE / "fixture.json"
    if args.regenerate_fixture:
        fixture = regenerate_fixture()
        if args.check:
            print("--regenerate-fixture with --check is meaningless", file=sys.stderr)
            return 2
        fixture_path.write_text(dump(fixture), encoding="utf-8")
    fixture = json.loads(fixture_path.read_text(encoding="utf-8"))

    files = build_all(fixture)
    files["fixture.json"] = fixture_path.read_text(encoding="utf-8")
    bad = 0
    for name, text in files.items():
        target = args.out / name
        if args.check:
            if not target.exists() or target.read_text(encoding="utf-8") != text:
                print(f"DIFFERS: {name}")
                bad += 1
        elif name != "fixture.json":
            target.write_text(text, encoding="utf-8")
    if args.check:
        print("goldens reproduce byte-for-byte" if not bad else f"{bad} golden(s) differ")
    else:
        print(f"wrote {len(files)} files to {args.out}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
