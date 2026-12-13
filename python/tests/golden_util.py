"""Load the Phase 1 goldens and build the fixture project from them."""

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd

from groupselect_engine.model.example_source import ExampleDataSource
from groupselect_engine.model.field_mode import GSAppFieldMode
from groupselect_engine.model.project import GSProject
from groupselect_engine.model.setup import GSSetup

GOLDEN_DIR = Path(__file__).resolve().parent / "golden"
if not GOLDEN_DIR.exists():  # tests/ sits next to python/ in the repo
    GOLDEN_DIR = Path(__file__).resolve().parents[2] / "tests" / "golden"


def golden(name: str):
    return json.loads((GOLDEN_DIR / f"{name}.json").read_text("utf-8"))


def _py(v):
    if v is None:
        return None
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, (np.floating, float)):
        return None if np.isnan(v) else float(v)
    if isinstance(v, np.bool_):
        return bool(v)
    if isinstance(v, (list, tuple)):
        return [_py(x) for x in v]
    return v


def df_json(df: pd.DataFrame) -> dict:
    """Same serialisation as the golden generator's."""
    return {
        "index": [_py(i) for i in df.index],
        "columns": [_py(c) for c in df.columns],
        "data": [
            [
                None
                if (not isinstance(v, (list, tuple)) and pd.isna(v))
                else _py(v)
                for v in row
            ]
            for row in df.itertuples(index=False, name=None)
        ],
    }


def df_fingerprint(df: pd.DataFrame) -> str:
    blob = json.dumps(df_json(df), ensure_ascii=False, sort_keys=False)
    return hashlib.sha256(blob.encode()).hexdigest()


def fixture_project() -> GSProject:
    """The project the goldens were recorded from."""
    fx = golden("fixture")
    project = GSProject(source=ExampleDataSource.default())
    project.fields_usage = {
        GSAppFieldMode[name]: list(ids)
        for name, ids in fx["fields_usage"].items()
    }
    project.terms = {
        int(k): [tuple(t) for t in v] for k, v in fx["terms"].items()
    }
    project.settings["pareto_probs"] = {
        int(k): v for k, v in fx["settings"]["pareto_probs"].items()
    }
    project.setups = [GSSetup.from_dict(s) for s in fx["setups"]]
    project._next_id = fx["next_id"]
    return project
