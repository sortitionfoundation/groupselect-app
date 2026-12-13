# The web UI (`ts/`)

Svelte 5 + TypeScript over `@sf/base-app` (linked from the sibling checkout,
`../../base-app/ts/packages/base-app`). The UI holds **no domain state**: Python owns it, the
UI keeps a keyed cache of view models (`ViewStore`) and two optimistic overlays.

```
src/
  api/        types.ts (view models, results)   methods.ts (the typed Api + key lists for the drift test)
  state/      app.ts            GroupSelectApp: client, stores, every user-level action
              useView.svelte.ts ViewStore / Readable -> runes
              tooltips.svelte.ts  participant hover text (lazy, 300 ms, cached by row)
  logic/      moves.ts          DragList <-> engine index conversions + the two overlay transforms
              exportTree.ts     the Export dialog's tri-state tree as pure functions
  participants/  Data (VirtualGrid + column menu) and Fields (terms table) subtabs
  generate/   five DragLists, manuals, settings form, sliders (createDraft), advanced + manual dialogs
  results/    tree + context menu, per-round grid (DragList per group), setup summary
  importing/  preview dialog (+ importLogic.ts)       exporting/  export dialog
  ui/         ContextMenu, PromptDialog, AboutDialog, HoverTip
  menus.ts    the menu bar, as data
```

## How a user action travels

`GroupSelectApp.mutate(method, params)` is the one door for mutating calls. It runs calls **one at
a time** (`serial`) and stamps `rev: views.currentRev()` on the methods that check it *when each
call starts*, so two quick drags never race each other into a `conflict`. The `Mutation` it gets
back is folded into the `ViewStore`, which re-renders only the views that changed. `guard()` turns
failures into the error dialog (`conflict` and `cancelled` are quiet: a toast / nothing).

Optimistic overlays (the plan's "exactly two"): `fields.usage` (a field dragged between lists) and
`results.grid` (a participant moved between groups; the stats blocks dim until Python's answer
lands). Both are rolled back by `createOverlay` when the call fails. Pareto sliders use
`createDraft` (debounced `input`, immediate `change`).

## Decisions worth knowing

* **Saving**: `project.save` marks the project clean and takes the file name *immediately*, so the
  UI takes the bytes with `project.snapshot` (changes nothing), writes the file, and only then
  calls `project.save`. A cancelled picker therefore leaves the project dirty.
* **Two `FileService`s.** `files` is the project document (it remembers where it was saved);
  `dataFiles` serves import and export. One service would let an export overwrite the project's
  save target (and a data file's path become "the project").
* **Exports** go through `export.run`, which remembers the settings for "Export" at once; a
  cancelled save picker afterwards leaves those settings set (the Qt app stored them only on
  success). Cheap to tighten later with an engine-side "commit" step.
* **Results labels carry the participant's 1-based number** (`"Ann Lee (12)"`); the hover tooltip
  parses it back to a row position for `participants.tooltip`. If labels ever stop ending in the
  index, that lookup quietly shows no tooltip.
* **Keyboard/accessibility.** Alt+Arrow reorders inside a list (base-app). Cross-list moves have
  a second path everywhere drag-and-drop exists: Enter / Shift+F10 / right-click on a field or a
  participant opens "Move to ..." (fields lists; groups in the results grid).
* **Styling** is scoped CSS over the `--sf-*` tokens of `@sf/base-app/theme.css` (see base-app's
  `docs/ts-runtime.md`), not Tailwind classes; map the tokens to a Tailwind theme in one place when
  the app is embedded in OpenDLP.
* The Participants "Ignore" tooltip still says the field is hidden, as in Qt (see
  `preserved-quirks.md`); the Data subtab shows every column.

## Tests

`pnpm test` (Node 20 is enough; `tests/support/global-setup.ts` polyfills `Map.groupBy` for
vitest's failure reporter).

* `tests/app.test.ts` mounts the **whole app in jsdom on the real Python engine**.
  `tests/support/bridge.py` serves `groupselect_engine` over stdio with the production
  dispatcher/`marshal`; `bridge.ts` is a `Transport` for it. Terminating the transport kills the
  process, so cancel-and-rehydrate is exercised for real. Needs `python/.venv` (`uv sync` in
  `../python`). `stubLayout()` gives jsdom the boxes that the pointer-event drag needs.
* `logic.test.ts`, `menus.test.ts`: pure functions. `drift.test.ts`: `schema/api.json` vs `Api`.
* `manifest.test.ts` validates `public/manifest.json` once `pnpm run runtime` has generated it
  (hashed wheel paths exist and match, URLs are relative). `pyodide-packages.test.ts`: the
  Pyodide package selection and its checksum verification. `version.test.ts`: web, desktop,
  engine and project-file versions agree.

These run in jsdom against the real Python engine over stdio, **not** in a browser. Real
Chromium + real Pyodide is covered by `e2e/` (Playwright: boot, load example, generate, export
XLSX, no third-party origins), which CI runs against the built site served under
`/groupselect-app/` and again against the deployed URL; see `deployment.md`.

## Running it

```
pnpm install
pnpm run runtime:cdn  # builds the four wheels + public/manifest.json; Pyodide from jsDelivr (DEV ONLY)
pnpm dev
```

(`pnpm run`, not `pnpm runtime`: pnpm 12 has a built-in `runtime` subcommand.)

`pnpm run runtime --vendor vendor --fetch-pyodide-packages` is the self-hosted form that CI uses
(see `deployment.md`). `--pyodide-packages DIR` takes a local Pyodide distribution instead.

**Every URL is relative.** `vite.config.ts` sets `base: "./"`, and the manifest's `indexURL` /
`wheelsUrl` resolve against the manifest's own URL, which `main.ts` hands to the worker in its
`name` (`manifest:<url>`). The same build therefore works at a domain root, under
`/groupselect-app/` on GitHub Pages, or inside an Electron protocol. Wheels are served from
content-hashed directories (`wheels/<sha12>/<file>`) and Pyodide from `pyodide-<version>/`, so a
long-cached file can never be mistaken for a newer build.

**openpyxl is not in Pyodide 314.** The plan's §5 table lists it as Pyodide-provided, but the
`pyodide-lock.json` of 314.0.8 has no `openpyxl` (nor `et-xmlfile`). XLSX import and export need
both as vendored pure-Python wheels, which are committed in `ts/vendor/` and installed first
(`--vendor vendor`). Without them the CSV paths work and XLSX fails inside the worker with a
missing-module error.

The engine runs under CPython 3.11/3.12 (pandas 2.3 and 3.0) in pytest, and under Pyodide 314
(Python 3.14, pandas 3.0.2) in the browser and Electron smoke tests in CI. The engine's own
pytest suite is **not** run inside Pyodide (see `open-issues.md`).
