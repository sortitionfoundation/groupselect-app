"""Write ``schema/api.json``: every method and view with its parameters.

::

    python -m groupselect_engine.schema.dump [path]

The file is committed; a pytest regenerates and diffs it, and a vitest
asserts that the TypeScript ``Api`` keys match ``methods``.
"""

import json
import sys
from pathlib import Path

from base_app.rpc.schema import describe
from groupselect_engine.api import registry, views

DEFAULT_PATH = Path(__file__).resolve().parents[3] / "schema" / "api.json"


def render() -> str:
    """The schema as the exact text that is committed."""
    return json.dumps(describe(registry, views), indent=1) + "\n"


def main(argv: list[str]) -> int:
    """Write the schema to ``argv[0]`` (default: the committed path)."""
    path = Path(argv[0]) if argv else DEFAULT_PATH
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(render(), encoding="utf-8")
    print(f"wrote {path}")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
