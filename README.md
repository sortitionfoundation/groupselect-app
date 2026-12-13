# GroupSelect

Splits the participants of a citizens' assembly (or similar event) into discussion groups,
diversified across the fields you choose, and lets you adjust the result by dragging. Built for the
[Sortition Foundation](https://www.sortitionfoundation.org/).

**Everything is calculated on your own device: participant data is never uploaded.** The app runs
the Python allocation code ([groupselect-lib](https://github.com/sortitionfoundation/groupselect-lib))
in [Pyodide](https://pyodide.org/) inside a Web Worker, under a Svelte user interface. The same
static bundle is

* a **web app** on GitHub Pages: https://sortitionfoundation.github.io/groupselect-app/, and
* a **desktop app** (Windows, macOS, Linux): an Electron wrapper around that bundle, no Python install.

> **Version 3.0.0 is a rewrite** of the PySide6/Qt app (versions up to 2.1.x, branch `2.x`).
> Old `.gspr` project files cannot be opened (the format is a clean break; opening one gives a
> clear message). See `docs/preserved-quirks.md` for what changed on purpose.

## How it fits together

```
 Svelte UI (ts/)  <-- RPC over postMessage -->  Web Worker: Pyodide + Python (python/)
      |                                           groupselect (algorithms)   datahandling (files)
      |                                           sf-base-app (plumbing)     groupselect_engine (this app)
      +-- web: GitHub Pages        +-- desktop: Electron (desktop/) serves the same bundle
```

| Path | What |
|---|---|
| `python/` | `groupselect_engine`: project model, computations, RPC methods and view models. Plain Python, tested with pytest, no browser needed |
| `ts/` | the Svelte app, the runtime build script, unit tests (jsdom, against the real engine) and Playwright browser tests (`ts/e2e/`) |
| `desktop/` | the Electron shell, packaging (`electron-builder`) and its tests |
| `docs/` | file format, API conventions, quirks, deployment, open issues, OpenDLP notes |
| `tests/golden/` | characterisation outputs of the old Qt app that the engine must reproduce |
| `.github/` | CI: tests, browser tests, GitHub Pages deploy, desktop packaging |

The generic parts live in sibling repositories, which must be checked out **next to** this one:

| Repo | Tag used | Role |
|---|---|---|
| [`base-app`](https://github.com/sortitionfoundation/base-app) | `v0.3.0` | RPC, project files, view registry, TypeScript runtime and UI primitives |
| [`datahandling`](https://github.com/sortitionfoundation/datahandling) | `v0.2.0` | reads CSV/XLSX from bytes |
| [`groupselect-lib`](https://github.com/sortitionfoundation/groupselect-lib) | `v0.4.0` | the allocation algorithms (not modified) |

## Develop

```bash
mkdir groupselect && cd groupselect          # any folder: the four repos side by side
for r in groupselect-app base-app datahandling groupselect-lib; do
  git clone https://github.com/sortitionfoundation/$r.git
done
# check out the tags above in the three siblings (or leave them on main when developing them)

(cd base-app/ts && pnpm install)
cd groupselect-app/python && uv sync && uv run pytest        # engine tests
cd ../ts && pnpm install
pnpm run runtime:cdn     # builds the wheels + manifest; Pyodide from a CDN (development only)
pnpm dev                 # http://localhost:5173
pnpm test && pnpm typecheck
```

`docs/web-ui.md` describes the UI, its tests and the runtime build; `docs/deployment.md` the CI
pipeline, the self-hosted build and the desktop packages; `desktop/README.md` the Electron shell.
Requirements: Python >= 3.11 with [uv](https://docs.astral.sh/uv/), Node >= 20, pnpm.

## Documentation

| | |
|---|---|
| `docs/web-ui.md` | the Svelte app: structure, state model, tests, running it |
| `docs/deployment.md` | CI/CD: web (GitHub Pages) and desktop (Windows Store, macOS, Linux), releases |
| `docs/project-file-format.md` | the `.gspr` project file |
| `docs/api-conventions.md` | engine API: wire names, params, mutations, views |
| `docs/preserved-quirks.md` | behaviour kept from the Qt app on purpose, bugs fixed, findings in groupselect-lib |
| `docs/open-issues.md` | known gaps and follow-ups |
| `docs/opendlp.md` | next steps for embedding in OpenDLP |
| `desktop/README.md` | the Electron app |
| `tests/golden/README.md` | the characterisation goldens |

## Licence

MIT, see `LICENSE.md`. Third-party components keep their own licences (see `docs/open-issues.md`
on the notices that still need to ship with the builds).
