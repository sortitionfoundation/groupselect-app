# Deployment

Two targets are built from **one static bundle** (`ts/dist`): the web app on GitHub Pages and the
desktop app (`desktop/`, an Electron wrapper that serves the same bundle). Both are built and
tested in GitHub Actions; nothing is built by hand.

## Pipeline (`.github/workflows/`)

| Workflow | Trigger | What it does |
|---|---|---|
| `ci.yml` | pull request, push to `main` | `tests`, `build`, `e2e` (nothing is deployed) |
| `pages.yml` | release published (pre-releases too), manual | checks the tag equals the app version, `tests`, `build`, `e2e`, then `deploy` to Pages, then `live` (the e2e again, against the deployed URL) |
| `desktop.yml` | release published, manual, PRs touching `desktop/` | `build`, then on Windows, macOS and Linux: unit tests, Electron smoke test, package, smoke test of the *packaged* app; Windows also checks the `.appx`; on a release the files are attached to it |
| `tests.yml` | reusable | pytest + ruff for base-app, datahandling and the engine; svelte-check + vitest for base-app and the app; the desktop shell's unit tests |
| `runtime.yml` | reusable | builds the wheels, downloads the Pyodide packages (sha256-verified against Pyodide's lock file), runs `vite build`, uploads the `site` artifact |
| `e2e.yml` | reusable | Playwright (Chromium) against the `site` artifact served under `/groupselect-app/` by `ts/scripts/serve-dist.mjs`, or against `site-url` |

`.github/actions/setup-workspace` checks out the sibling repos next to `groupselect-app` (the build
and the pnpm `link:` dependency assume that layout) and installs uv, Node 22, pnpm 12.8.1 and the
JavaScript dependencies. Its defaults pin the siblings to release tags: `base-app` `v0.3.0`,
`datahandling` `v0.2.0`, `groupselect-lib` `v0.4.0`. Bump them deliberately when a sibling changes.

Web and desktop ship **identical bytes** of the app: both consume the `site` artifact.

## What is tested where

| Check | Where |
|---|---|
| Engine logic, goldens of the old Qt app | pytest (`python/`), `tests.yml` |
| The whole UI on the real engine (jsdom, stdio) | vitest (`ts/tests/`), `tests.yml` |
| Boot Pyodide, load example, generate, export XLSX, no third-party origins, in real Chromium | `ts/e2e/` via `e2e.yml`, before and after the Pages deploy |
| The Electron shell from source: `app://`, preload bridge (no Node in the page), boot, example, Quit | `desktop/e2e/`, Windows + macOS + Linux |
| The **packaged** app (asar, `resources/site`, `app.isPackaged`) | the same tests with `GS_EXECUTABLE` set, after packaging (non-blocking on macOS until signing exists) |
| The Windows `.appx`: identity, publisher, version `a.b.c.0`, `runFullTrust`, logos, bundle location | `desktop/scripts/check_appx.py`, Windows job |
| Installing the `.appx`, Windows Certification Kit, installing the dmg/deb/AppImage | **not tested** (see `open-issues.md`) |

Measured in CI (from disk or from `github.io`, cold): Pyodide + numpy + pandas + our wheels boot
to an interactive app in about 5 s in Chromium and 6-8 s in Electron. Sizes: site artifact 14 MB
(compressed); Windows `.appx` ~170 MB, `.zip` ~160 MB; macOS `.dmg` ~130 MB per architecture; Linux
AppImage + deb ~245 MB together.

## One version

`ts/package.json`, `desktop/package.json`, `python/pyproject.toml` and
`python/groupselect_engine/__init__.py` carry the same version (`ts/tests/version.test.ts` fails
otherwise). The Microsoft Store needs the version to **increase with every submission**; the old Qt
app reached 2.1.3, so this line starts at 3.0.0.

## Releasing

1. Bump the version in the four places (and `python/uv.lock`), merge to `main`.
2. Publish a GitHub release tagged `v<version>` (a pre-release is fine). Publishing triggers both:
   `pages.yml` deploys the web app, and `desktop.yml` builds all packages and attaches them to the
   release. Each refuses a tag that differs from the app version.
3. Windows Store: download the `.appx` from the release and upload it in Partner Center (manual).
   The identity in `desktop/electron-builder.yml` must equal Partner Center -> Product identity.

Pushes to `main` run the tests and browser tests (`ci.yml`) but **do not deploy**; the live site
changes only on a release or a manual run of "Deploy web app" (Actions -> Run workflow). Note that a
pre-release also deploys: use a manual run, not a release, to try a build on Pages. The `attach` job
has not yet run for a real release.

## One-time GitHub settings (done)

* Settings -> Pages -> Source: **GitHub Actions**.
* Settings -> Environments -> `github-pages` -> Deployment branches and tags: a **branch** rule
  `main` (manual runs) and a **tag** rule `v*` (a release runs on its tag). The ref type matters:
  a *branch* rule named `v*` does not match a tag, and the `deploy` job would fail.
* With a custom domain later: set it under Pages; nothing in the build depends on the URL, but the
  `live` job in `pages.yml` has the `github.io` URL hard-coded.

## Browser tests

`ts/e2e/` is its own small package (own `pnpm-lock.yaml`) so Playwright is only installed where it
runs. Locally: build once (`pnpm run runtime --vendor vendor --fetch-pyodide-packages && pnpm build`
in `ts/`), then `pnpm install && pnpm exec playwright install chromium && pnpm test` in `ts/e2e/`.
`SITE_URL=... pnpm test` tests any deployed URL; `BOOT_BUDGET_MS` sets the cold-boot budget.

## Caching on Pages

Pages sets a short `Cache-Control` (about 10 minutes) and cannot be configured. Wheels and Pyodide
are addressed by content hash / version, and the worker fetches `manifest.json` with
`cache: "no-cache"`. A browser holding a stale `index.html` right after a deploy can still ask for a
file the new deploy no longer has; a service worker (not built yet) would fix that and add offline use.

## Things that went wrong once (so they do not again)

* pnpm >= 11 ignores `pnpm.onlyBuiltDependencies` in `package.json` and fails on unapproved
  install scripts: build-script approvals live in `desktop/pnpm-workspace.yaml` (`allowBuilds`).
* `node --test tests/` fails on Node 22; use plain `node --test`.
* `upload-artifact` takes one glob **per line**.
* Closing an Electron window with unsaved changes opens a native dialog that waits for a human:
  test teardown exits the process directly.
* `pnpm runtime` is a built-in pnpm 12 command; the script is run with `pnpm run runtime`.
