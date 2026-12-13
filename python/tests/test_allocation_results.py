import pytest

from base_app.testing.harness import CallError
from golden_util import golden
from groupselect_engine.compute import scores


def setup_fields(app, algorithm="Legacy", **settings):
    app.call("importing.loadExample")
    for f, mode in ((0, "Label"), (2, "Diversify"), (3, "Diversify"), (5, "Cluster")):
        app.call("fields.move", {"field_id": f, "mode": mode})
    app.call("generate.setSettings", {"changes": {
        "algorithm": algorithm, "n_allocations": 2, "n_attempts": 5, "seed": 3, **settings}})
    return app


@pytest.mark.parametrize("algorithm", ["Legacy", "DREAM", "HERMES"])
def test_run_each_algorithm_creates_a_setup(new_app, algorithm):
    setup_fields(new_app, algorithm)
    m = new_app.call("allocation.run", {})
    p = new_app.ctx.project
    assert len(p.setups) == 1 and p.setups[0].name == "Setup 1"
    s = p.setups[0]
    assert s.allocation_names == ["Round 1", "Round 2"]
    assert m["result"]["setup_id"] == s.setup_id
    assert m["result"]["allocation_ids"] == s.allocation_ids
    assert m["result"]["diversity"].endswith("%") and m["result"]["meeting"].endswith("%")
    assert all(sorted(x for g in a.groups for x in g) == list(range(110)) for a in s.allocations)
    assert (p.selected_setup, p.selected_allocation) == (s.setup_id, None)
    assert m["dirty"] is True
    assert m["views"]["results.tree"]["selected"] == {"setup_id": s.setup_id, "allocation_id": None}
    assert "results.grid" in m["invalidated"]  # nothing fetched yet


def test_run_into_an_existing_setup_adds_rounds(new_app):
    setup_fields(new_app)
    new_app.call("allocation.run", {})
    sid = new_app.ctx.project.setups[0].setup_id
    new_app.call("allocation.run", {"setup_id": sid})
    s = new_app.ctx.project.setups[0]
    assert s.allocation_names == ["Round 1", "Round 2", "Round 3", "Round 4"]
    assert len(set(s.allocation_ids)) == 4
    new_app.call("allocation.run", {})
    assert [x.name for x in new_app.ctx.project.setups] == ["Setup 1", "Setup 2"]
    with pytest.raises(CallError) as ei:
        new_app.call("allocation.run", {"setup_id": 999})
    assert ei.value.kind == "not_found"


def test_progress_snapshot_first_then_phases(new_app):
    setup_fields(new_app, "DREAM")
    new_app.call("allocation.run", {}, want_progress=True)
    ev = new_app.last_events
    assert ev[0]["kind"] == "snapshot"
    assert ev[0]["data"]["bytes"].data[:2] == b"\x1f\x8b"  # a gzip project file
    phases = [(e["data"]["phase"], e["data"]["step"]) for e in ev if e["kind"] == "progress"]
    assert phases[0][0] == "preparing"
    assert [p for p in phases if p[0] == "round"] == [("round", 1), ("round", 2)]
    assert phases[-2:] == [("scoring", None), ("storing", None)]


def test_legacy_reports_raw_fractions(new_app):
    setup_fields(new_app, "Legacy")
    new_app.call("allocation.run", {}, want_progress=True)
    prog = [e["data"] for e in new_app.last_events if e["kind"] == "progress"]
    attempts = [d for d in prog if d["phase"] == "attempts"]
    assert attempts and all(d["steps"] is None for d in attempts)
    assert attempts[0]["fraction"] == 0.0


def test_snapshot_rehydrates_the_project_as_before_the_run(new_app):
    setup_fields(new_app)
    new_app.call("allocation.run", {}, want_progress=True)
    snap = new_app.last_events[0]["data"]["bytes"].data
    other = type(new_app)(new_app.registry, __import__("groupselect_engine.api", fromlist=["x"]).make_context())
    other.call("project.open", {"bytes": snap})
    assert other.ctx.project.setups == []  # taken BEFORE the run
    assert other.ctx.project.fields_usage == new_app.ctx.project.fields_usage


def test_manuals_use_positions_not_labels(new_app):
    setup_fields(new_app, "Legacy")
    new_app.call("generate.addManual", {"participant": 110, "group": 0})  # last label
    from groupselect_engine.methods.allocation import manuals_by_position

    assert manuals_by_position(new_app.ctx.project) == {109: 0}
    new_app.call("allocation.run", {})  # the old app raised here (label 110)
    assert len(new_app.ctx.project.setups) == 1


def test_manual_with_dream_or_hermes_is_a_clear_user_error(new_app):
    expected = golden("manuals_contract")["per_algorithm_observed_behaviour"]
    assert expected["HERMES manuals={0: 0}"]["error"] == "TypeError"
    setup_fields(new_app, "HERMES")
    new_app.call("generate.addManual", {"participant": 1, "group": 0})
    with pytest.raises(CallError, match="cannot handle manual") as ei:
        new_app.call("allocation.run", {})
    assert ei.value.kind == "user" and new_app.ctx.project.setups == []


def test_run_preconditions(new_app):
    with pytest.raises(CallError, match="No participants"):
        new_app.call("allocation.run", {})
    setup_fields(new_app)
    new_app.call("generate.setSettings", {"changes": {"n_part_per_group": 8}})
    new_app.call("generate.addManual", {"participant": 1, "group": 13})
    new_app.call("generate.setSettings", {"changes": {"n_part_per_group": 20}})
    with pytest.raises(CallError, match="does not exist"):
        new_app.call("allocation.run", {})
    new_app.call("generate.setSettings", {"changes": {"n_part_per_group": 200}})
    with pytest.raises(CallError, match="larger than the number"):
        new_app.call("allocation.run", {})


def test_library_input_errors_become_user_errors(new_app, monkeypatch):
    import groupselect_engine.methods.allocation as alloc

    def bad_input(**kwargs):
        raise Exception("Error: Random seed incorrect!")

    monkeypatch.setattr(alloc, "allocate_pandas", bad_input)
    setup_fields(new_app, "HERMES")
    with pytest.raises(CallError, match="error occurred during allocation") as ei:
        new_app.call("allocation.run", {})
    assert ei.value.kind == "user"


def test_same_seed_is_reproducible(new_app):
    setup_fields(new_app)
    new_app.call("allocation.run", {})
    new_app.call("allocation.run", {})
    a, b = new_app.ctx.project.setups
    assert [x.groups for x in a.allocations] == [x.groups for x in b.allocations]


def test_stale_rev_rejects_the_run(new_app):
    setup_fields(new_app)
    rev = new_app.ctx.rev
    new_app.call("generate.setSettings", {"changes": {"seed": 4}})
    with pytest.raises(CallError) as ei:
        new_app.call("allocation.run", {"rev": rev})
    assert ei.value.kind == "conflict" and new_app.ctx.project.setups == []


# -- results ---------------------------------------------------------------------


def test_tree_select_rename(loaded):
    t = loaded.fetch({"key": "results.tree"})["results.tree"]
    assert [s["name"] for s in t["setups"]] == ["HERMES+Legacy", "DREAM"]
    assert [a["name"] for a in t["setups"][0]["allocations"]] == ["Round 1", "Round 2", "Round 3", "Round 4"]
    assert t["selected"] is None
    s, a = t["setups"][0]["setup_id"], t["setups"][0]["allocations"][1]["allocation_id"]
    m = loaded.call("results.select", {"setup_id": s, "allocation_id": a})
    assert m["dirty"] is False  # selecting is not an edit
    assert m["views"]["results.tree"]["selected"] == {"setup_id": s, "allocation_id": a}
    loaded.call("results.select", {})
    assert loaded.ctx.project.selected_setup is None
    with pytest.raises(CallError):
        loaded.call("results.select", {"setup_id": s, "allocation_id": 999})

    loaded.call("results.rename", {"setup_id": s, "name": " Mine "})
    loaded.call("results.rename", {"setup_id": s, "allocation_id": a, "name": "Final"})
    p = loaded.ctx.project
    assert p.setups[0].name == "Mine" and p.setups[0].allocations[1].name == "Final"
    assert loaded.ctx.dirty is True
    with pytest.raises(CallError, match="must not be empty"):
        loaded.call("results.rename", {"setup_id": s, "name": "  "})


def test_deleting_a_round_keeps_ids_and_exports_consistent(loaded):
    p = loaded.ctx.project
    s = p.setups[0]
    ids = list(s.allocation_ids)
    loaded.call("results.select", {"setup_id": s.setup_id, "allocation_id": ids[1]})
    loaded.call("results.delete", {"setup_id": s.setup_id, "allocation_id": ids[1]})
    assert s.allocation_ids == [ids[0], ids[2], ids[3]]
    assert len(s.allocation_names) == len(s.allocations) == 3  # one record, no skew
    assert (p.selected_setup, p.selected_allocation) == (None, None)
    from groupselect_engine.compute.export import resolve_components
    from groupselect_engine.model.export_settings import GSExportSelection

    names = [n for n, _ in resolve_components(p, GSExportSelection(setups={s.setup_id: "all"}))]
    assert names == ["HERMES+Legacy - Summary", "HERMES+Legacy - Round 1",
                     "HERMES+Legacy - Round 3", "HERMES+Legacy - Round 4"]
    loaded.call("results.delete", {"setup_id": s.setup_id})
    assert [x.name for x in p.setups] == ["DREAM"]
    with pytest.raises(CallError) as ei:
        loaded.call("results.delete", {"setup_id": s.setup_id})
    assert ei.value.kind == "not_found"


def test_summary_of_a_setup_without_rounds_is_empty_not_a_crash(loaded):
    p = loaded.ctx.project
    s = p.setups[1]
    for a in list(s.allocations):
        loaded.call("results.delete", {"setup_id": s.setup_id, "allocation_id": a.allocation_id})
    v = loaded.fetch({"key": "results.summary", "params": {"setup_id": s.setup_id}})["results.summary"]
    assert v["empty"] is True and v["columns"] == []


def test_a_move_refreshes_the_open_grid_in_the_same_call(loaded):
    p = loaded.ctx.project
    s, a = p.setups[0], p.setups[0].allocations[0]
    params = {"setup_id": s.setup_id, "allocation_id": a.allocation_id}
    before = loaded.fetch({"key": "results.grid", "params": params})["results.grid"]
    m = loaded.call("results.moveParticipant", {**params, "from_group": 0, "from_row": 0,
                                               "to_group": 1, "to_row": 0})
    after = m["views"]["results.grid"]
    assert after["rev"] == m["rev"] > before["rev"]
    assert after["groups"][0]["size"] == before["groups"][0]["size"] - 1
    assert after["groups"][1]["size"] == before["groups"][1]["size"] + 1
    assert after["cells"][1][0] == before["cells"][0][0]
    # the allocation as a whole is unchanged (ties may list in another order)
    assert sorted(after["overallBlock"].split("\n")) == sorted(before["overallBlock"].split("\n"))
    assert after["groups"][0]["statsBlock"] != before["groups"][0]["statsBlock"]


def test_mapped_labels_and_diversity_agree_with_the_scores_module(loaded):
    p = loaded.ctx.project
    s, a = p.setups[0], p.setups[0].allocations[0]
    v = loaded.fetch({"key": "results.grid", "params": {
        "setup_id": s.setup_id, "allocation_id": a.allocation_id}})["results.grid"]
    d = scores.allocation_diversity(p.pdata_mapped, p.fields_display(), a.groups)
    assert v["diversityBlock"] == f"\n\nDiversity:\n{d:.1%}"
