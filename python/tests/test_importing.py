import io

import openpyxl
import pytest

from base_app.testing.harness import CallError


def xlsx_bytes(rows, sheets=None):
    wb = openpyxl.Workbook()
    ws = wb.active
    ws.title = "People"
    for r in rows:
        ws.append(r)
    for name, extra in (sheets or {}).items():
        w = wb.create_sheet(name)
        for r in extra:
            w.append(r)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


CSV = b"Name;Gender;Age\nAnn;F;34\nBo;M;29\nCy;;41\nDee;F;52\n"


def upload(app, name="people.csv", data=CSV):
    return app.call("importing.upload", {"file_name": name, "bytes": data})


def test_upload_describes_the_file(new_app):
    u = upload(new_app)
    assert (u["fileName"], u["fileType"], u["sheets"]) == ("people.csv", "csv", None)
    assert u["file_token"].startswith("f")
    x = upload(new_app, "a.xlsx", xlsx_bytes([["h"]], {"Other": [["x"]]}))
    assert x["fileType"] == "xls" and x["sheets"] == ["People", "Other"]


@pytest.mark.parametrize(
    "name,data,match",
    [
        ("a.txt", b"x", "could not be determined"),
        ("a.xlsx", b"junk", "not a readable Excel"),
        ("old.xls", b"\xd0\xcf\x11\xe0\xa1\xb1\x1a\xe1x", r"\.xlsx"),
    ],
)
def test_bad_uploads_are_user_errors(new_app, name, data, match):
    with pytest.raises(CallError, match=match) as ei:
        upload(new_app, name, data)
    assert ei.value.kind == "user"


def test_too_large_upload_refused(new_app, monkeypatch):
    import groupselect_engine.context as c

    monkeypatch.setattr(c, "MAX_UPLOAD_BYTES", 10)
    with pytest.raises(CallError, match="too large"):
        upload(new_app)


def test_preview_is_a_pure_window_with_suggestions(new_app):
    t = upload(new_app)["file_token"]
    v = new_app.fetch(
        {"key": "import.preview", "params": {"file_token": t, "config": {}}}
    )["import.preview"]
    assert v["nRows"] == 5 and v["nColumns"] == 3
    assert v["rowLabels"] == ["1", "2", "3", "4", "5"]
    assert v["cols"] == [0, 1, 2]
    assert v["cells"][0] == ["Name", "Ann", "Bo", "Cy", "Dee"]
    assert v["cells"][1][3] is None  # the empty Gender cell, not ""
    assert v["suggested"] == {"first": 2, "last": 5}
    assert [c["excel"] for c in v["columns"]] == ["A", "B", "C"]
    assert v["sepOptions"][1] == {"value": ";", "label": "Semicolon (;)"}
    # rows are windowed
    w = new_app.fetch(
        {"key": "import.preview",
         "params": {"file_token": t, "row0": 3, "rows": 10}}
    )["import.preview"]
    assert w["rowLabels"] == ["4", "5"] and w["row0"] == 3
    assert w["dataToken"] == v["dataToken"]


def test_preview_reacts_to_separator_and_sheet_and_is_never_invalidated(new_app):
    t = upload(new_app)["file_token"]
    v = new_app.fetch(
        {"key": "import.preview",
         "params": {"file_token": t, "config": {"sep": ","}}}
    )["import.preview"]
    assert v["nColumns"] == 1
    x = upload(new_app, "a.xlsx", xlsx_bytes([["h"]], {"Other": [["p", "q"]]}))
    o = new_app.fetch(
        {"key": "import.preview",
         "params": {"file_token": x["file_token"], "config": {"sheet_name": "Other"}}}
    )["import.preview"]
    assert o["nColumns"] == 2 and o["config"]["sheet_name"] == "Other"
    with pytest.raises(CallError, match="no sheet named"):
        new_app.fetch(
            {"key": "import.preview",
             "params": {"file_token": x["file_token"], "config": {"sheet_name": "Nope"}}}
        )
    new_app.call("importing.loadExample")  # a mutation...
    assert new_app.ctx.views.get("import.preview").inline is False


def test_bad_config_is_a_user_error(new_app):
    t = upload(new_app)["file_token"]
    with pytest.raises(CallError) as ei:
        new_app.fetch({"key": "import.preview",
                       "params": {"file_token": t, "config": {"sep": "ab"}}})
    assert ei.value.kind == "user"


def test_unknown_token(new_app):
    with pytest.raises(CallError, match="no longer available") as ei:
        new_app.fetch({"key": "import.preview", "params": {"file_token": "f99"}})
    assert ei.value.kind == "not_found"


def test_detect_headings_mirrors_the_dialog(new_app):
    t = upload(new_app)["file_token"]
    r = new_app.call("importing.detectHeadings",
                     {"file_token": t, "row": 1, "columns": [0, 1, 2]})
    assert r["names"] == [
        {"index": 0, "name": "Name"},
        {"index": 1, "name": "Gender"},
        {"index": 2, "name": "Age"},
    ]
    assert new_app.call("importing.detectHeadings",
                        {"file_token": t, "row": 99, "columns": [0]})["names"] == []


def commit(app, token, columns=None, config=None):
    cols = columns or [{"index": 0, "name": "Name"}, {"index": 1, "name": "Gender"},
                       {"index": 2, "name": "Age"}]
    return app.call("importing.commit",
                    {"file_token": token, "columns": cols,
                     "config": config if config is not None else {"first": 2}})


def test_commit_imports_text_with_missing_cells_as_empty_strings(new_app):
    m = commit(new_app, upload(new_app)["file_token"])
    assert m["result"] == {"title": "people.csv", "rows": 4, "columns": 3,
                           "resultsCleared": False}
    p = new_app.ctx.project
    assert list(p.pdata.index) == [1, 2, 3, 4]
    assert p.pdata[1].tolist() == ["F", "M", "", "F"]  # not NaN
    assert p.pdata.map(lambda v: isinstance(v, str)).all().all()
    assert p.column_naming == {0: "Name", 1: "Gender", 2: "Age"}
    # every column claimed by Ignore; the dialog's views are refreshed inline
    assert p.fields_usage[p.fields_usage.__class__ and list(p.fields_usage)[0]] == [0, 1, 2]
    assert m["views"]["participants.meta"]["nRows"] == 4
    assert m["dirty"] is True


def test_commit_a_column_subset_keeps_original_ids(new_app):
    t = upload(new_app)["file_token"]
    commit(new_app, t, [{"index": 2, "name": "Age"}, {"index": 0, "name": None}])
    p = new_app.ctx.project
    assert list(p.pdata.columns) == [0, 2]  # sorted, ids kept
    assert p.column_name(0) == "A" and p.column_name(2) == "Age"
    assert p.pdata[2].tolist() == ["34", "29", "41", "52"]


def test_commit_validation(new_app):
    t = upload(new_app)["file_token"]
    with pytest.raises(CallError, match="at least one column"):
        new_app.call("importing.commit", {"file_token": t, "columns": []})
    with pytest.raises(CallError, match="twice"):
        commit(new_app, t, [{"index": 0}, {"index": 0}])
    with pytest.raises(CallError) as ei:
        commit(new_app, t, [{"index": 9}])
    assert ei.value.kind == "user"  # a column the file does not have
    with pytest.raises(CallError, match="no participants"):
        commit(new_app, t, config={"first": 50})


def test_excel_import_converts_numbers_and_dates_to_text(new_app):
    import datetime

    data = xlsx_bytes([["n", "v"], ["a", 1], ["b", 2.5], ["c", datetime.datetime(2020, 1, 2)],
                       ["d", None]])
    t = upload(new_app, "x.xlsx", data)["file_token"]
    commit(new_app, t, [{"index": 0}, {"index": 1}], {"first": 2})
    assert new_app.ctx.project.pdata[1].tolist() == ["1", "2.5", "2020-01-02 00:00:00", ""]


def test_import_replaces_data_and_clears_results_only_when_it_must(loaded):
    t = upload(loaded)["file_token"]
    assert loaded.ctx.project.setups
    m = commit(loaded, t)
    assert m["result"]["resultsCleared"] is True
    assert loaded.ctx.project.setups == []
    assert loaded.ctx.project.selected_setup is None


def test_update_reloads_the_same_settings_from_a_new_upload(new_app):
    commit(new_app, upload(new_app)["file_token"])
    edited = b"Name;Gender;Age\nAnn;F;34\nBo;M;30\nCy;;41\nDee;F;52\n"
    m = new_app.call("importing.update", {"file_token": upload(new_app, "people.csv", edited)["file_token"]})
    assert m["result"]["rows"] == 4 and m["result"]["resultsCleared"] is False
    assert new_app.ctx.project.pdata[2].tolist()[1] == "30"
    assert new_app.ctx.project.column_naming == {0: "Name", 1: "Gender", 2: "Age"}


def test_update_needs_a_file_for_file_sources_and_data_at_all(new_app):
    with pytest.raises(CallError, match="no imported data"):
        new_app.call("importing.update", {})
    commit(new_app, upload(new_app)["file_token"])
    with pytest.raises(CallError, match="choose the file"):
        new_app.call("importing.update", {})


def test_update_keeps_results_when_the_row_count_is_unchanged(loaded):
    m = loaded.call("importing.update", {})
    assert m["result"]["resultsCleared"] is False
    assert loaded.ctx.project.setups


def test_examples(new_app):
    cat = new_app.call("importing.exampleCatalog")
    assert cat["default"] == "default.csv" and "sf_f_40.csv" in cat["predefined"]
    assert cat["synthetic"] == [20, 40, 60, 80, 100]
    m = new_app.call("importing.loadExample", {"kind": "synthetic", "n": 40})
    assert m["result"]["rows"] == 40 and m["result"]["columns"] == 13
    m = new_app.call("importing.loadExample", {"kind": "predefined", "name": "sf_f_40.csv"})
    assert m["result"]["rows"] == 40
    m = new_app.call("importing.loadExample")
    assert m["result"]["title"] == "Example data: default.csv"
    for bad in ({"kind": "predefined"}, {"kind": "synthetic", "n": 7},
                {"kind": "predefined", "name": "nope.csv"}, {"kind": "x"}):
        with pytest.raises(CallError):
            new_app.call("importing.loadExample", bad)


def test_update_redraws_synthetic_examples(new_app):
    new_app.call("importing.loadExample", {"kind": "synthetic", "n": 20})
    before = new_app.ctx.project.pdata.copy()
    tok = new_app.ctx.project.source.token()
    new_app.call("importing.update", {})
    p = new_app.ctx.project
    assert p.pdata.shape == before.shape
    assert p.source.token() != tok or not p.pdata.equals(before)


def test_release(new_app):
    t = upload(new_app)["file_token"]
    new_app.call("importing.release", {"file_token": t})
    new_app.call("importing.release", {"file_token": t})  # idempotent
    with pytest.raises(CallError, match="no longer available"):
        new_app.call("importing.detectHeadings", {"file_token": t, "row": 1, "columns": [0]})


def test_only_a_few_uploads_are_kept(new_app):
    tokens = [upload(new_app)["file_token"] for _ in range(5)]
    with pytest.raises(CallError, match="no longer available"):
        new_app.call("importing.release", {"file_token": "x"}) if False else (
            new_app.call("importing.detectHeadings", {"file_token": tokens[0], "row": 1, "columns": [0]}))
    new_app.call("importing.detectHeadings", {"file_token": tokens[-1], "row": 1, "columns": [0]})
