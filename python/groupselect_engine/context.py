"""The engine's context: project, views, uploaded files, preview cache."""

from collections import OrderedDict
from typing import Any

import pandas as pd
from datahandling import DataSource as RawFile
from datahandling import FileConfig, read

from base_app.context import BaseContext
from base_app.errors import NotFoundError, UserError
from base_app.views.registry import ViewRegistry
from groupselect_engine import APP_ID, __version__
from groupselect_engine.errors import user_errors
from groupselect_engine.model.project import GSProject

#: Uploaded files kept in the worker at once (older ones are dropped).
MAX_UPLOADS = 3
#: Largest file accepted, in bytes.
MAX_UPLOAD_BYTES = 64 * 1024 * 1024
#: Parsed previews kept (scrolling must not re-parse the sheet).
MAX_PREVIEWS = 4


class UploadStore:
    """Files the user picked in the import dialog, by token."""

    def __init__(self) -> None:
        """Create an empty store."""
        self._files: OrderedDict[str, RawFile] = OrderedDict()
        self._counter = 0

    def add(self, raw: RawFile) -> str:
        """Keep `raw`; return its token. Drops the oldest beyond the cap."""
        if len(raw.data) > MAX_UPLOAD_BYTES:
            raise UserError(
                f"{raw.title!r} is too large to import "
                f"(limit {MAX_UPLOAD_BYTES // (1024 * 1024)} MiB)."
            )
        self._counter += 1
        token = f"f{self._counter}"
        self._files[token] = raw
        while len(self._files) > MAX_UPLOADS:
            self._files.popitem(last=False)
        return token

    def get(self, token: str) -> RawFile:
        """Return the file for `token`."""
        try:
            return self._files[token]
        except KeyError:
            raise NotFoundError(
                "The selected file is no longer available. "
                "Please choose it again."
            ) from None

    def release(self, token: str) -> None:
        """Forget a file (no error if it is already gone)."""
        self._files.pop(token, None)


class EngineContext(BaseContext[GSProject]):
    """Everything an RPC handler or view builder can reach."""

    def __init__(self, views: ViewRegistry | None = None):
        """Create a context with no project open."""
        if views is None:
            from groupselect_engine.registry import views as shared

            views = shared
        super().__init__(GSProject, APP_ID, __version__, views)
        self.uploads = UploadStore()
        self._previews: OrderedDict[tuple, pd.DataFrame] = OrderedDict()

    def preview_frame(self, token: str, config: FileConfig) -> pd.DataFrame:
        """The whole sheet of an uploaded file, parsed once per settings."""
        raw = self.uploads.get(token)
        key = (token, config.sheet_name, config.sep, config.quotechar,
               config.decimal)
        if key not in self._previews:
            with user_errors():
                self._previews[key] = read(raw, config)
            while len(self._previews) > MAX_PREVIEWS:
                self._previews.popitem(last=False)
        self._previews.move_to_end(key)
        return self._previews[key]

    def status(self) -> dict[str, Any]:
        """``app.status``: the base status plus what the UI needs to enable."""
        project = self.projects._project
        status = super().status()
        status.update(
            {
                "hasData": bool(project and project.has_data),
                "nParticipants": (
                    len(project.pdata) if project and project.has_data else 0
                ),
                "nSetups": len(project.setups) if project else 0,
                "canExport": bool(project and project.has_data),
                "canRepeatExport": bool(project and project.export_settings),
            }
        )
        return status
