"""Phase 1 goldens reproduced by the engine's compute layer (byte-for-byte).

The primary correctness gate. Everything here is a pure function of the
fixture project; the Qt models' on-screen content is covered in
test_golden_views.py.
"""

import io

import numpy as np
import pandas as pd
import pytest
from datahandling import excel_col_name

from golden_util import df_fingerprint, df_json, golden
from groupselect import Algorithm
from groupselect_engine.compute import export, stats, tables
from groupselect_engine.model.example_source import (
    ExampleDataSource,
    SYNTHETIC_SIZES,
    predefined_names,
)
from groupselect_engine.model.export_settings import (
    GSExportSelection,
    GSExportSettings,
)
from groupselect_engine.model.project import GSProject
from groupselect_engine.model.setup import GSSetup, next_unique_name
from groupselect_engine.model import settings as gs_settings


def test_fixture_is_the_recorded_one(project):
    assert project.fields_display() == golden("dataframes")["fields_display"]
    assert {str(k): v for k, v in project.column_naming.items()} == golden(
        "dataframes"
    )["column_naming"]


def test_raw_mapped_terminology_tables(project):
    g = golden("dataframes")
    assert df_json(tables.raw_table(project)) == g["raw"]
    assert df_json(tables.mapped_table(project)) == g["mapped"]
    assert df_json(tables.terminology_table(project)) == g["terminology"]


def test_unlisted_terms_map_to_nan_quirk_is_preserved(project):
    q = golden("dataframes")["partial_terms_quirk"]
    project.terms = {2: [("Female", "Woman"), ("Male", "Man")]}
    col = project.pdata_mapped[2]
    assert [None if pd.isna(v) else v for v in col] == q["mapped_column_2"]
    assert int(col.isna().sum()) == q["n_nan"]


def test_allocation_tables(project):
    g = golden("allocation_frames")
    seen = set()
    for setup in project.setups:
        for allocation in setup.allocations:
            key = f"{setup.name} / {allocation.name}"
            seen.add(key)
            assert df_json(tables.allocation_table(project, allocation)) == g[key]
    assert seen == set(g)


def test_setup_summaries(project):
    g = golden("setup_summaries")
    for setup in project.setups:
        assert df_json(tables.summary_table(project, setup)) == g[setup.name]


# -- resolve_components --------------------------------------------------------


def _selections(project):
    s1, s2 = project.setups
    return {
        "empty": GSExportSelection(),
        "raw_mapped_terminology": GSExportSelection(
            raw_data=True, mapped_data=True, terminology=True
        ),
        "all_results": GSExportSelection(all_results=True),
        "all_results_and_raw": GSExportSelection(
            raw_data=True, all_results=True
        ),
        "setup1_all": GSExportSelection(setups={s1.setup_id: "all"}),
        "setup2_summary_only": GSExportSelection(
            setups={s2.setup_id: "summary_only"}
        ),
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


def test_resolve_components_every_scope(project):
    g = golden("components")
    for name, selection in _selections(project).items():
        got = [
            {
                "sheet": n,
                "shape": list(df.shape),
                "sha256": df_fingerprint(df),
            }
            for n, df in export.resolve_components(project, selection)
        ]
        assert got == g[name], name


def test_setup_without_allocations_yields_nothing(project):
    project.setups.append(GSSetup("Empty", 500))
    sel = GSExportSelection(setups={500: "all"})
    assert export.resolve_components(project, sel) == []
    assert golden("components")["setup_without_allocations"] == []


def test_sheet_name_rules():
    g = golden("components")["sheet_names"]
    assert {
        raw: export.sanitize_sheet_name(raw) for raw in g["sanitize"]
    } == g["sanitize"]
    used: set = set()
    names = [
        "Setup 1 - Summary",
        "Setup 1 - Summary",
        "Setup 1 - Summary",
        "A" * 40,
        "A" * 40,
        "A" * 31,
    ]
    assert [export.unique_sheet_name(n, used) for n in names] == g[
        "unique_sequence"
    ]


# -- statistics text blocks ---------------------------------------------------


def test_stats_blocks_percent_and_plain(project):
    g = golden("stats_blocks")
    pm = project.pdata_mapped
    fields = tables.display_fields(project)
    n_total = len(pm)
    allocation = project.setups[0].allocations[0]
    p_all = np.concatenate(allocation.groups)
    group = allocation.groups[0]
    cases = {
        "population_percent": (None, 8.0, n_total, True),
        "population_plain": (None, 8.0, n_total, False),
        "allocation_plain": (
            p_all, len(p_all) / len(allocation.groups), len(p_all), False,
        ),
        "allocation_percent": (
            p_all, len(p_all) / len(allocation.groups), len(p_all), True,
        ),
        "group_plain": (list(group), len(group), len(group), False),
        "empty_subset_plain_total_0": ([], 0.0, 0, False),
    }
    for name, (positions, avg, total, pct) in cases.items():
        lines = stats.field_blocks(pm, fields, positions, avg, total, pct)
        assert lines == g[name]["field_stats_lines"], name
        block = stats.combine("Header", total, "Subheader:", lines)
        assert block == g[name]["combined_block"], name


# -- naming, settings, examples -----------------------------------------------


def test_naming(project):
    g = golden("naming")
    assert {
        "Setup|empty": next_unique_name("Setup", []),
        "Setup|two": next_unique_name("Setup", ["Setup 1", "Setup 2"]),
        "Setup|renamed": next_unique_name("Setup", ["Mine", "Setup 2"]),
        "Setup|taken_3": next_unique_name("Setup", ["Setup 3", "x"]),
        "Setup|gap": next_unique_name("Setup", ["Setup 1", "Setup 3", "Setup 4"]),
        "Round|empty": next_unique_name("Round", []),
        "Round|one_custom": next_unique_name("Round", ["Custom"]),
        "Round|r1_r2": next_unique_name("Round", ["Round 1", "Round 2"]),
        "Round|bump_chain": next_unique_name(
            "Round", ["Round 2", "Round 3", "Round 4"]
        ),
    } == g["next_unique_name"]
    assert project.next_setup_name() == g["project_next_setup_name"]
    assert [s.next_allocation_name() for s in project.setups] == g[
        "setup_next_allocation_name"
    ]
    assert [s.allocation_names for s in project.setups] == g[
        "fixture_default_allocation_names"
    ]
    assert [project.next_id() for _ in range(3)] == g["project_next_id_sequence"]
    assert {str(n): excel_col_name(n) for n in map(int, g["excel_col_name"])} == g[
        "excel_col_name"
    ]


def test_settings_template_and_algorithm_relevance():
    g = golden("settings")
    assert gs_settings.settings_template == g["settings_template"]
    assert {
        a.name: sorted(s) for a, s in gs_settings.ALGORITHM_SETTINGS.items()
    } == g["ALGORITHM_SETTINGS"]


def test_example_data_shapes():
    g = golden("example_data")
    assert predefined_names() == sorted(g["predefined"])
    for name, expected in g["predefined"].items():
        src = ExampleDataSource.predefined(name)
        df = src.imported_data
        assert src.title == expected["title"]
        assert list(df.shape) == expected["shape"]
        assert [int(df.index[0]), int(df.index[-1])] == expected["index_first_last"]
        assert {str(k): v for k, v in src.column_naming.items()} == expected[
            "column_naming"
        ]
        assert [str(v) for v in df.iloc[0]] == expected["first_row"]
    assert tuple(int(n) for n in g["synthetic"]) == SYNTHETIC_SIZES
    for n, expected in g["synthetic"].items():
        src = ExampleDataSource.synthetic(int(n))
        df = src.imported_data
        assert src.title == expected["title"]
        assert list(df.shape) == expected["shape"]
        assert {str(k): v for k, v in src.column_naming.items()} == expected[
            "column_naming"
        ]
        assert [int(df.index[0]), int(df.index[-1])] == expected["index_first_last"]
        assert [df.iloc[0, 0], df.iloc[-1, 0]] == expected[
            "first_column_first_last"
        ]


# -- export bytes ---------------------------------------------------------------


def test_csv_export_bytes(project):
    g = golden("exports")
    s1 = project.setups[0]

    def csv(sel, sep=";", quote='"'):
        data, mime = export.export_bytes(
            project, GSExportSettings("csv", sep, quote, sel)
        )
        assert mime == "text/csv"
        return data.decode("utf-8")

    sid = s1.setup_id
    summary = GSExportSelection(setups={sid: "summary_only"})
    assert csv(summary) == g["csv_summary_semicolon"]
    assert csv(summary, ",") == g["csv_summary_comma"]
    assert csv(summary, "\t", "'") == g["csv_summary_tab_apostrophe"]
    one = GSExportSelection(setups={sid: {s1.allocation_ids[0]}})
    assert csv(one) == g["csv_allocation_semicolon"]
    raw = csv(GSExportSelection(raw_data=True))
    assert raw.splitlines()[:4] == g["csv_raw_head"]
    both = csv(GSExportSelection(raw_data=True, mapped_data=True))
    assert g["csv_first_component_only_equals_raw"] is (both == raw)


def test_xlsx_export_content(project):
    g = golden("exports")
    data, mime = export.export_bytes(
        project,
        GSExportSettings(
            "xlsx",
            selection=GSExportSelection(
                raw_data=True, mapped_data=True, terminology=True, all_results=True
            ),
        ),
    )
    assert mime.endswith("spreadsheetml.sheet")
    sheets = pd.read_excel(io.BytesIO(data), sheet_name=None, header=None, dtype=object)
    assert list(sheets) == g["xlsx_all_sheet_order"]
    assert {
        name: {"shape": list(df.shape), "sha256": df_fingerprint(df)}
        for name, df in sheets.items()
    } == g["xlsx_all"]


def test_nothing_to_export_is_a_user_error(project):
    from base_app.errors import UserError

    with pytest.raises(UserError) as ei:
        export.export_bytes(
            project,
            GSExportSettings("xlsx", selection=GSExportSelection(setups={999: "all"})),
        )
    assert str(ei.value) == golden("exports")["nothing_to_export_error"]["message"]
