"""The engine's API: importing this module registers every method and view.

::

    from groupselect_engine.api import registry, make_context
    handler = make_handler(registry, make_context())   # in the worker
"""

from groupselect_engine import context as _context
from groupselect_engine.methods import (  # noqa: F401
    allocation,
    exporting,
    fields,
    generate,
    importing,
    participants,
    results,
)
from groupselect_engine.registry import registry, views
from groupselect_engine.views import (  # noqa: F401
    exporting as _view_exporting,
    fields as _view_fields,
    generate as _view_generate,
    importing as _view_importing,
    participants as _view_participants,
    results as _view_results,
)

__all__ = ["make_context", "registry", "views"]


def make_context() -> "_context.EngineContext":
    """A fresh context (one per worker) bound to the shared views."""
    return _context.EngineContext(views)
