"""The one shared method registry and view registry."""

from base_app.rpc.builtin import install_builtin
from base_app.rpc.registry import Registry
from base_app.views.registry import ViewRegistry

registry = Registry()
views = ViewRegistry()
install_builtin(registry, views)

#: Views that show what the current fields/terms make of the results.
RESULT_VIEWS = ("results.grid", "results.summary")
