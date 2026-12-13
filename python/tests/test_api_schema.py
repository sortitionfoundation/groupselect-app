import json
import subprocess
import sys
from pathlib import Path

from base_app.rpc.schema import describe
from groupselect_engine.api import registry, views

SCHEMA = Path(__file__).resolve().parents[2] / "schema" / "api.json"


def test_every_invalidated_view_exists():
    known = set(views.keys())
    for spec in registry.specs():
        for key in spec.invalidates:
            assert key == "*" or key in known, (spec.name, key)


def test_mutating_methods_declare_what_they_invalidate():
    # (selection, ping, ... change no view; everything else must say so)
    silent = {"project.save"}  # status only (added automatically)
    for spec in registry.specs():
        if spec.mutating and spec.name not in silent:
            assert spec.invalidates, spec.name


def test_edits_carry_a_rev_where_a_stale_ui_could_corrupt():
    checked = {s.name for s in registry.specs() if s.checks_rev}
    assert {
        "allocation.run", "results.moveParticipant", "fields.move",
        "generate.setSettings", "generate.addManual", "export.run",
        "participants.setTerm",
    } <= checked


def test_committed_schema_is_up_to_date():
    current = describe(registry, views)
    assert json.loads(SCHEMA.read_text("utf-8")) == current, (
        "schema/api.json is stale; run: python -m groupselect_engine.schema.dump"
    )


def test_schema_dump_module_reproduces_the_file(tmp_path):
    out = tmp_path / "api.json"
    subprocess.run(
        [sys.executable, "-m", "groupselect_engine.schema.dump", str(out)],
        check=True,
    )
    assert out.read_text("utf-8") == SCHEMA.read_text("utf-8")


def test_the_engine_has_no_gui_dependencies():
    code = (
        "import sys; import groupselect_engine.api;"
        "bad=[m for m in ('PySide6','jsonpickle','PyQt5','tkinter') if m in sys.modules];"
        "print(bad)"
    )
    out = subprocess.run([sys.executable, "-c", code], capture_output=True, text=True, check=True)
    assert out.stdout.strip() == "[]"
