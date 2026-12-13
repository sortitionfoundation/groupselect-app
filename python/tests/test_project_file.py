import gzip
import json

import pandas as pd
import pytest
from hypothesis import given, settings as hsettings, strategies as st

from base_app.project.file import (
    ProjectMigrationError,
    decode_project,
    encode_project,
)
from base_app.testing.harness import CallError
from groupselect_engine import APP_ID, __version__
from groupselect_engine.model.data_source import frame_to_dict
from groupselect_engine.model.example_source import ExampleDataSource
from groupselect_engine.model.export_settings import (
    GSExportSelection,
    GSExportSettings,
)
from groupselect_engine.model.field_mode import GSAppFieldMode
from groupselect_engine.model.file_source import FileDataSource
from groupselect_engine.model.project import GSProject
from groupselect_engine.model.setup import GSAllocation, GSSetup
from datahandling import FileConfig, FileType


def roundtrip(project):
    raw = encode_project(project, APP_ID, __version__)
    return decode_project(raw, GSProject, APP_ID)


def test_fixture_project_round_trips(project):
    project.manuals = {7: 0, 100: 3}
    project.export_settings = GSExportSettings(
        "csv", ",", "'", GSExportSelection(setups={1: {2, 3}, 4: "summary_only"})
    )
    project.selected_setup = project.setups[0].setup_id
    again = roundtrip(project)
    assert again == project
    assert again.manuals == {7: 0, 100: 3}  # int keys came back as ints
    assert again.terms[2] == project.terms[2]
    assert all(isinstance(k, int) for k in again.settings["pareto_probs"])
    assert again.pdata_mapped.equals(project.pdata_mapped)


def test_file_layout_matches_the_documented_schema(project):
    project.manuals = {7: 0}
    d = json.loads(gzip.decompress(encode_project(project, APP_ID, "x")))
    assert d["schema_version"] == 2 and d["app_id"] == "GroupSelect"
    data = d["data"]
    assert set(data) == {
        "source", "terms", "fields_usage", "manuals", "settings", "setups",
        "selected_setup", "selected_allocation", "export_settings", "next_id",
    }
    assert set(data["source"]) == {"kind", "column_naming", "data", "example"}
    assert set(data["source"]["data"]) == {"index", "columns", "values"}
    assert list(data["fields_usage"]) == ["Ignore", "Keep", "Label", "Diversify", "Cluster"]
    assert data["manuals"] == {"7": 0}  # str keys on the wire
    assert list(data["terms"]) == ["2", "5"]
    assert set(data["settings"]["pareto_probs"]) == {"2", "3", "4"}
    assert set(data["setups"][0]) == {"name", "setup_id", "allocation_names",
                                     "allocation_ids", "ensemble"}
    assert "mapped" not in json.dumps(data).lower()  # the cache is not saved
    assert "file_path" not in json.dumps(data)


def test_the_mapped_cache_is_not_serialised_and_rebuilt(project):
    project.pdata_mapped  # populate
    raw = encode_project(project, APP_ID, "x")
    assert len(raw) < 20_000
    again = decode_project(raw, GSProject, APP_ID)
    assert again._mapped is None and again.pdata_mapped is not None


def test_file_source_round_trips_without_the_original_bytes():
    import datahandling

    raw = datahandling.DataSource("p.csv", b"n;g\nA;x\nB;\n")
    src = FileDataSource.from_import(raw, FileConfig(first=2), {1: "G", 0: None})
    p = GSProject(source=src)
    p.reconcile()
    again = roundtrip(p)
    s = again.source
    assert isinstance(s, FileDataSource) and s.raw is None
    assert (s.filename, s.file_type, s.config) == ("p.csv", FileType.CSV, FileConfig(first=2))
    assert s.column_naming == {0: None, 1: "G"}
    assert s.imported_data[1].tolist() == ["x", ""]


def test_v1_files_from_the_desktop_app_are_refused_kindly():
    old = gzip.compress(json.dumps({
        "format": "base-app-project", "app_id": "GroupSelect",
        "app_version": "v1.0.0", "schema_version": 1,
        "data": {"py/object": "GSProject.GSProject"},
    }).encode())
    with pytest.raises(ProjectMigrationError, match="desktop version"):
        decode_project(old, GSProject, APP_ID)


@pytest.mark.parametrize(
    "mutate,match",
    [
        (lambda d: d["terms"].update({"x": []}), "integer key"),
        (lambda d: d["terms"].update({"99": [["a", "b"]]}), "unknown column"),
        (lambda d: d["fields_usage"].update({"Ignore": [99]}), "unknown column"),
        (lambda d: d["fields_usage"].update({"Bogus": []}), "unknown field usage"),
        (lambda d: d["settings"].update({"seed": -3}), "at least"),
        (lambda d: d["settings"].update({"algorithm": "X"}), "one of"),
        (lambda d: d["settings"]["pareto_probs"].update({"2": 0.9}), "between"),
        (lambda d: d["setups"][0]["ensemble"][0][0].append(5000), "does not exist"),
        (lambda d: d["setups"][0]["allocation_ids"].pop(), "differ in length"),
        (lambda d: d["source"]["data"]["values"][0].__setitem__(0, 5), "must be text"),
        (lambda d: d["source"].update({"kind": "weird"}), "unknown data source"),
        (lambda d: d.update(export_settings={"format": "pdf"}), "unknown export format"),
    ],
)
def test_inconsistent_files_are_rejected_with_a_file_error(project, mutate, match):
    from base_app.project.file import IncompatibleProjectFileError

    env = json.loads(gzip.decompress(encode_project(project, APP_ID, "x")))
    mutate(env["data"])
    with pytest.raises(IncompatibleProjectFileError, match=match):
        decode_project(gzip.compress(json.dumps(env).encode()), GSProject, APP_ID)


def test_stale_selection_is_dropped_not_fatal(project):
    env = json.loads(gzip.decompress(encode_project(project, APP_ID, "x")))
    env["data"]["selected_setup"] = 12345
    env["data"]["selected_allocation"] = 1
    p = decode_project(gzip.compress(json.dumps(env).encode()), GSProject, APP_ID)
    assert (p.selected_setup, p.selected_allocation) == (None, None)


def test_older_files_missing_newer_settings_get_defaults(project):
    env = json.loads(gzip.decompress(encode_project(project, APP_ID, "x")))
    del env["data"]["settings"]["swap_rounds"]
    p = decode_project(gzip.compress(json.dumps(env).encode()), GSProject, APP_ID)
    assert p.settings["swap_rounds"] == 1


# -- via RPC --------------------------------------------------------------------


def test_save_and_open_through_rpc(loaded):
    saved = loaded.call("project.save", {"file_name": "my project"})
    r = saved["result"]
    assert r["file_name"] == "my project.gspr" and r["mime"] == "application/gzip"
    assert saved["dirty"] is False
    assert saved["views"]["app.status"]["file_name"] == "my project.gspr"
    other = type(loaded)(loaded.registry, __import__("groupselect_engine.api", fromlist=["x"]).make_context())
    m = other.call("project.open", {"bytes": r["bytes"], "file_name": "my project.gspr"})
    assert m["dirty"] is False
    assert other.ctx.project == loaded.ctx.project
    assert m["views"]["app.status"]["nSetups"] == 2
    assert m["views"]["app.status"]["hasData"] is True


def test_opening_garbage_is_a_user_error_and_changes_nothing(loaded):
    with pytest.raises(CallError) as ei:
        loaded.call("project.open", {"bytes": b"not a project"})
    assert ei.value.kind == "user"
    assert loaded.ctx.project.setups


def test_status_view(new_app):
    s = new_app.fetch({"key": "app.status"})["app.status"]
    assert s["status"] == "open" and s["dirty"] is False and s["hasData"] is False
    assert s["canExport"] is False and s["canRepeatExport"] is False
    new_app.call("importing.loadExample")
    s = new_app.fetch({"key": "app.status"})["app.status"]
    assert s["dirty"] is True and s["nParticipants"] == 110 and s["canExport"] is True
    new_app.call("project.close")
    assert new_app.fetch({"key": "app.status"})["app.status"]["status"] == "closed"


def test_every_edit_marks_the_project_dirty(loaded):
    """Dragging, manuals, sliders, settings used to forget set_unsaved()."""
    p = loaded.ctx.project
    s, a = p.setups[0], p.setups[0].allocations[0]
    edits = [
        ("results.moveParticipant", {"setup_id": s.setup_id, "allocation_id": a.allocation_id,
                                     "from_group": 0, "from_row": 0, "to_group": 1, "to_row": 0}),
        ("generate.addManual", {"participant": 1, "group": 0}),
        ("generate.setPareto", {"field_id": 2, "prob": 0.1}),
        ("generate.setSettings", {"changes": {"seed": 2}}),
        ("fields.move", {"field_id": 6, "mode": "Keep"}),
        ("participants.setTerm", {"field_id": 2, "found": "Male", "used": "M"}),
        ("participants.renameColumn", {"field_id": 6, "name": "reg"}),
        ("results.rename", {"setup_id": s.setup_id, "name": "x"}),
    ]
    for method, params in edits:
        loaded.call("project.save")
        assert loaded.ctx.dirty is False
        m = loaded.call(method, params)
        assert m["dirty"] is True and loaded.ctx.dirty is True, method


# -- property: from_dict(to_dict(p)) == p -----------------------------------------

text = st.text(alphabet=st.characters(blacklist_categories=("Cs",), max_codepoint=0x2FFF), max_size=6)


@st.composite
def projects(draw):
    n_cols = draw(st.integers(1, 5))
    col_ids = sorted(draw(st.sets(st.integers(0, 40), min_size=n_cols, max_size=n_cols)))
    n_rows = draw(st.integers(1, 8))
    values = [[draw(text) for _ in col_ids] for _ in range(n_rows)]
    frame = pd.DataFrame(values, index=range(1, n_rows + 1), columns=col_ids, dtype=object)
    naming = {c: draw(st.one_of(st.none(), text.filter(bool))) for c in col_ids}
    source = ExampleDataSource({"type": "predefined", "name": "default.csv"}, frame, naming)
    project = GSProject(source=source)
    modes = list(GSAppFieldMode)
    for c in col_ids:
        project.fields_usage[draw(st.sampled_from(modes))].append(c)
    for c in draw(st.sets(st.sampled_from(col_ids))):
        project.terms[c] = [(draw(text), draw(text)) for _ in range(draw(st.integers(0, 3)))]
    project.manuals = draw(st.dictionaries(st.integers(1, n_rows), st.integers(0, 5), max_size=4))
    project.settings["pareto_probs"] = draw(
        st.dictionaries(st.sampled_from(col_ids), st.floats(0.0, 0.5), max_size=3)
    )
    for key in ("n_part_per_group", "n_allocations", "n_attempts", "seed", "swap_rounds", "cluster_tables"):
        project.settings[key] = draw(st.integers(1, 50))
    project.settings["pareto_prob"] = draw(st.floats(0.0, 0.5))
    project.settings["algorithm"] = draw(st.sampled_from(["Legacy", "DREAM", "HERMES"]))
    for _ in range(draw(st.integers(0, 3))):
        setup = GSSetup(draw(text), project.next_id())
        for _ in range(draw(st.integers(0, 3))):
            perm = draw(st.permutations(range(n_rows)))
            cut = draw(st.integers(0, n_rows))
            setup.allocations.append(
                GSAllocation(project.next_id(), draw(text), [list(perm[:cut]), list(perm[cut:])])
            )
        project.setups.append(setup)
    if project.setups and draw(st.booleans()):
        project.selected_setup = project.setups[0].setup_id
        if project.setups[0].allocations and draw(st.booleans()):
            project.selected_allocation = project.setups[0].allocations[0].allocation_id
    if draw(st.booleans()):
        sel = GSExportSelection(
            raw_data=draw(st.booleans()), all_results=draw(st.booleans()),
            setups={
                project.next_id(): draw(st.one_of(
                    st.just("all"), st.just("summary_only"),
                    st.sets(st.integers(1, 99), min_size=1).map(set)))
                for _ in range(draw(st.integers(0, 2)))
            },
        )
        project.export_settings = GSExportSettings(
            draw(st.sampled_from(["xlsx", "csv"])), draw(st.sampled_from([",", ";", "\t"])),
            draw(st.sampled_from(['"', "'"])), sel)
    return project


@given(projects())
@hsettings(max_examples=150)
def test_from_dict_of_to_dict_is_the_identity_through_real_json(project):
    wire = json.loads(json.dumps(project.to_dict()))  # str keys, like a file
    again = GSProject.from_dict(wire)
    assert again == project
    assert again.manuals == project.manuals
    assert again.settings["pareto_probs"] == project.settings["pareto_probs"]
    assert all(type(k) is int for k in again.manuals)
    assert all(type(k) is int for k in again.terms)
    assert all(type(k) is int for k in again.settings["pareto_probs"])
    assert again.to_dict() == project.to_dict()


@given(projects())
@hsettings(max_examples=40)
def test_file_bytes_round_trip(project):
    assert roundtrip(project) == project
