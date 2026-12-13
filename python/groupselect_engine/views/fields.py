"""View of the Generate tab's five field-usage lists."""

from groupselect_engine.context import EngineContext
from groupselect_engine.helpers import field_ref
from groupselect_engine.model.field_mode import (
    FIELD_MODE_LABELS,
    FIELD_MODE_TOOLTIPS,
    GSAppFieldMode,
)
from groupselect_engine.registry import views


@views.view("fields.usage")
def usage(ctx: EngineContext, _p) -> dict:
    """The lists in left-to-right order (Ignore, Keep, Label, ...)."""
    project = ctx.project
    return {
        "modes": [
            {
                "mode": mode.name,
                "label": FIELD_MODE_LABELS[mode],
                "tooltip": FIELD_MODE_TOOLTIPS[mode],
                "fields": [
                    field_ref(project, f) for f in project.fields_usage[mode]
                ],
            }
            for mode in GSAppFieldMode
        ]
    }
