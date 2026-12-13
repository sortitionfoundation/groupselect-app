"""View of the Export dialog: what can be exported, and sensible defaults."""

from groupselect_engine.context import EngineContext
from groupselect_engine.helpers import QUOTE_OPTIONS, SEP_OPTIONS
from groupselect_engine.model.export_settings import GSExportSelection
from groupselect_engine.registry import views


@views.view("export.tree")
def tree(ctx: EngineContext, _p) -> dict:
    """Components, setups and rounds, plus the last export and defaults."""
    project = ctx.project
    setups = [
        {
            "setup_id": s.setup_id,
            "name": s.name,
            "allocations": [
                {"allocation_id": a.allocation_id, "name": a.name}
                for a in s.allocations
            ],
        }
        for s in project.setups
    ]
    has_data = project.has_data
    xlsx_default = GSExportSelection(
        raw_data=has_data,
        mapped_data=has_data,
        terminology=has_data,
        all_results=bool(project.setups),
    )
    csv_default = GSExportSelection()
    if project.setups and project.setups[0].allocations:
        first = project.setups[0]
        first_id = first.allocations[0].allocation_id
        csv_default.setups[first.setup_id] = {first_id}
    return {
        "hasData": has_data,
        "setups": setups,
        "settings": (
            project.export_settings.to_dict()
            if project.export_settings
            else None
        ),
        "defaults": {
            "xlsx": xlsx_default.to_dict(),
            "csv": csv_default.to_dict(),
        },
        "sepOptions": SEP_OPTIONS,
        "quoteOptions": QUOTE_OPTIONS,
    }
