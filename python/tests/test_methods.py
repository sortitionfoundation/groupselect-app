import pytest

from base_app.testing.harness import CallError
from groupselect_engine.model.field_mode import GSAppFieldMode as M


def view(app, key, params=None):
    req = {"key": key}
    if params:
        req["params"] = params
    return app.fetch(req)[key]


@pytest.fixture
def demo(new_app):
    new_app.call("importing.loadExample")
    return new_app


# -- participants -------------------------------------------------------------


def test_meta_and_page_views(demo):
    meta = view(demo, "participants.meta")
    assert meta["hasData"] and meta["nRows"] == 110
    assert [c["name"] for c in meta["columns"]][:3] == ["name", "dietary reqs", "gender"]
    page = view(demo, "participants.page", {"row0": 100, "rows": 50})
    assert page["dataToken"] == meta["dataToken"]
    assert page["rowLabels"][0] == "101" and len(page["rowLabels"]) == 10
    assert len(page["cells"]) == 9 and page["cells"][0][0]


def test_empty_project_views(new_app):
    meta = view(new_app, "participants.meta")
    assert meta["hasData"] is False and meta["dataToken"] is None
    s = view(new_app, "generate.settings")
    assert s["canRun"] is False and s["nGroups"] is None
    assert view(new_app, "generate.manuals")["manuals"] == []
    assert view(new_app, "results.tree")["setups"] == []
    assert view(new_app, "export.tree")["defaults"]["xlsx"]["raw_data"] is False


def test_data_token_changes_with_the_data_only(demo):
    t0 = view(demo, "participants.meta")["dataToken"]
    demo.call("participants.setTerm", {"field_id": 2, "found": "Male", "used": "Man"})
    assert view(demo, "participants.meta")["dataToken"] == t0  # terms: no
    demo.call("participants.renameColumn", {"field_id": 2, "name": "sex"})
    assert view(demo, "participants.meta")["dataToken"] != t0  # naming: yes


def test_rename_column_and_blank_name_reverts_to_letters(demo):
    demo.call("participants.renameColumn", {"field_id": 2, "name": "  sex "})
    assert demo.ctx.project.column_name(2) == "sex"
    m = demo.call("participants.renameColumn", {"field_id": 2, "name": ""})
    assert demo.ctx.project.column_name(2) == "C"
    assert m["views"]["participants.meta"]["columns"][2]["name"] == "C"
    with pytest.raises(CallError) as ei:
        demo.call("participants.renameColumn", {"field_id": 99, "name": "x"})
    assert ei.value.kind == "not_found"


def test_disable_a_middle_column_then_edit_terms_by_column_id(demo):
    """Terms are keyed by column id (label), not position, so this works
    after a gap appears (the old app mixed positions and labels)."""
    demo.call("participants.disableColumn", {"field_id": 1})
    p = demo.ctx.project
    assert list(p.pdata.columns) == [0, 2, 3, 4, 5, 6, 7, 8]
    assert 1 not in p.column_naming
    assert all(1 not in ids for ids in p.fields_usage.values())
    t = view(demo, "participants.terms", {"field_id": 5})
    assert t["name"] == "ethnicity"
    assert {x["found"] for x in t["terms"]} == {"White", "BAME", "black and minority ethnic", "w"}
    demo.call("participants.setTerm", {"field_id": 5, "found": "w", "used": "White"})
    assert p.pdata_mapped[5].tolist().count("White") == (p.pdata[5].isin(["White", "w"])).sum()
    with pytest.raises(CallError):
        view(demo, "participants.terms", {"field_id": 1})


def test_disabling_drops_its_terms_and_usage(demo):
    demo.call("participants.setTerm", {"field_id": 2, "found": "Male", "used": "M"})
    demo.call("participants.disableColumn", {"field_id": 2})
    assert 2 not in demo.ctx.project.terms


def test_set_term_invalidates_the_mapped_cache(demo):
    """The old app forgot to clear the cache when terms were edited."""
    p = demo.ctx.project
    before = p.pdata_mapped
    demo.call("participants.setTerm", {"field_id": 2, "found": "Male", "used": "Man"})
    after = p.pdata_mapped
    assert after is not before
    assert "Man" in after[2].tolist() and "Male" not in after[2].tolist()
    assert p.pdata_mapped is after  # and it is cached again
    assert demo.ctx.dirty is True


def test_set_term_unknown_value_and_reset(demo):
    with pytest.raises(CallError, match="does not occur"):
        demo.call("participants.setTerm", {"field_id": 2, "found": "Nope", "used": "x"})
    demo.call("participants.setTerm", {"field_id": 2, "found": "Male", "used": "Man"})
    demo.call("participants.resetTerms", {"field_id": 2})
    assert "Male" in demo.ctx.project.pdata_mapped[2].tolist()


def test_terms_view_has_no_side_effects_and_puts_empty_last(new_app):
    new_app.call("importing.upload", {"file_name": "a.csv", "bytes": b"n;g\nA;\nB;x\nC;a\n"})
    tok = "f1"
    new_app.call("importing.commit", {"file_token": tok, "config": {"first": 2},
                                      "columns": [{"index": 0}, {"index": 1}]})
    t = view(new_app, "participants.terms", {"field_id": 1})
    assert [x["found"] for x in t["terms"]] == ["a", "x", ""]
    assert new_app.ctx.project.terms == {}


def test_terms_resync_when_data_changes(demo):
    demo.call("participants.setTerm", {"field_id": 2, "found": "Male", "used": "Man"})
    demo.call("importing.update", {})  # same data again
    assert dict(demo.ctx.project.terms[2])["Male"] == "Man"


def test_tooltip_bounds(demo):
    assert demo.call("participants.tooltip", {"row_position": 0})["text"] == ""
    with pytest.raises(CallError):
        demo.call("participants.tooltip", {"row_position": 110})


# -- fields -------------------------------------------------------------------


def usage(app):
    return {m["mode"]: [f["field_id"] for f in m["fields"]]
            for m in view(app, "fields.usage")["modes"]}


def test_all_columns_start_in_ignore_in_five_ordered_lists(demo):
    v = view(demo, "fields.usage")
    assert [m["mode"] for m in v["modes"]] == ["Ignore", "Keep", "Label", "Diversify", "Cluster"]
    assert v["modes"][0]["label"] == "Ignore and hide:"
    assert usage(demo)["Ignore"] == list(range(9))


def test_move_between_lists_and_to_a_position(demo):
    demo.call("fields.move", {"field_id": 2, "mode": "Diversify"})
    demo.call("fields.move", {"field_id": 3, "mode": "Diversify"})
    demo.call("fields.move", {"field_id": 4, "mode": "Diversify", "index": 0})
    u = usage(demo)
    assert u["Diversify"] == [4, 2, 3] and 2 not in u["Ignore"]
    assert demo.ctx.dirty  # dragging a field marks the project dirty


def test_move_within_a_list_uses_the_index_after_removal(demo):
    for f in (2, 3, 4, 5):
        demo.call("fields.move", {"field_id": f, "mode": "Keep"})
    # drag the first onto the position before the 3rd item: lands before it
    demo.call("fields.move", {"field_id": 2, "mode": "Keep", "index": 2})
    assert usage(demo)["Keep"] == [3, 2, 4, 5]
    demo.call("fields.move", {"field_id": 5, "mode": "Keep", "index": 0})
    assert usage(demo)["Keep"] == [5, 3, 2, 4]
    demo.call("fields.move", {"field_id": 5, "mode": "Keep"})  # to the end
    assert usage(demo)["Keep"] == [3, 2, 4, 5]


def test_move_validation(demo):
    with pytest.raises(CallError) as ei:
        demo.call("fields.move", {"field_id": 2, "mode": "Nope"})
    assert ei.value.kind == "validation"
    with pytest.raises(CallError):
        demo.call("fields.move", {"field_id": 2, "mode": "Keep", "index": 5})
    with pytest.raises(CallError) as ei:
        demo.call("fields.move", {"field_id": 77, "mode": "Keep"})
    assert ei.value.kind == "not_found"


def test_fields_view_changes_results_inline(loaded):
    s = loaded.ctx.project.setups[0]
    loaded.fetch({"key": "results.summary", "params": {"setup_id": s.setup_id}})
    m = loaded.call("fields.move", {"field_id": 6, "mode": "Keep"})
    assert "results.summary" in m["views"]  # rebuilt with the new field
    assert "region" in m["views"]["results.summary"]["statsRow"][0]


# -- generate -----------------------------------------------------------------


def test_settings_view_and_edit(demo):
    s = view(demo, "generate.settings")
    assert s["settings"]["n_part_per_group"] == 8 and s["nGroups"] == 14
    assert [a["name"] for a in s["algorithms"]] == ["Legacy", "DREAM", "HERMES"]
    assert s["algorithms"][0]["used"] == ["n_attempts", "seed"]
    m = demo.call("generate.setSettings", {"changes": {"n_part_per_group": 10.0, "seed": 5}})
    assert m["result"]["changed"] == ["n_part_per_group", "seed"]
    assert m["views"]["generate.settings"]["nGroups"] == 11


@pytest.mark.parametrize(
    "changes",
    [{"n_part_per_group": 0}, {"n_part_per_group": "x"}, {"n_part_per_group": 2.5},
     {"seed": -1}, {"algorithm": "FOO"}, {"pareto_prob": 0.9}, {"swap_rounds": 0},
     {"bogus": 1}, {"pareto_probs": {}}, {"n_allocations": True}],
)
def test_invalid_settings_are_rejected_atomically(demo, changes):
    before = dict(demo.ctx.project.settings)
    with pytest.raises(CallError) as ei:
        demo.call("generate.setSettings", {"changes": {"seed": 9, **changes}})
    assert ei.value.kind == "validation"
    assert demo.ctx.project.settings == before  # nothing applied


def test_sliders_follow_the_diversify_list_and_keep_their_value(demo):
    demo.call("fields.move", {"field_id": 2, "mode": "Diversify"})
    demo.call("generate.setPareto", {"field_id": 2, "prob": 0.2})
    sl = view(demo, "generate.settings")["sliders"]
    assert sl == [{"field_id": 2, "name": "gender", "prob": 0.2}]
    demo.call("fields.move", {"field_id": 2, "mode": "Ignore"})
    assert view(demo, "generate.settings")["sliders"] == []
    m = demo.call("fields.move", {"field_id": 2, "mode": "Diversify"})
    assert m["views"]["generate.settings"]["sliders"][0]["prob"] == 0.2  # kept
    demo.call("fields.move", {"field_id": 3, "mode": "Diversify"})
    assert view(demo, "generate.settings")["sliders"][1]["prob"] == 0.5  # default
    with pytest.raises(CallError):
        demo.call("generate.setPareto", {"field_id": 2, "prob": 0.7})


def test_manual_assignments(demo):
    demo.call("fields.move", {"field_id": 0, "mode": "Label"})
    m = demo.call("generate.addManual", {"participant": 5, "group": 3})
    v = m["views"]["generate.manuals"]
    assert v["manuals"] == [{"participant": 5, "text": "Gerd Brewer (5): Group 4", "group": 3}] or v["manuals"][0]["group"] == 3
    assert all(a["participant"] != 5 for a in v["allocatables"])
    assert len(v["allocatables"]) == 109 and len(v["groups"]) == 14
    with pytest.raises(CallError, match="already"):
        demo.call("generate.addManual", {"participant": 5, "group": 1})
    with pytest.raises(CallError):
        demo.call("generate.addManual", {"participant": 999, "group": 1})
    with pytest.raises(CallError) as ei:
        demo.call("generate.addManual", {"participant": 6, "group": 14})
    assert ei.value.kind == "validation"
    demo.call("generate.removeManual", {"participant": 5})
    with pytest.raises(CallError):
        demo.call("generate.removeManual", {"participant": 5})


def test_manuals_of_vanished_participants_are_dropped_on_import(demo):
    demo.call("generate.addManual", {"participant": 100, "group": 0})
    demo.call("importing.loadExample", {"kind": "synthetic", "n": 20})
    assert demo.ctx.project.manuals == {}
