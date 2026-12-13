# GroupSelect desktop

An Electron shell around the static web bundle (`../ts/dist`). No Python sidecar and no native
compile step: the engine runs in Pyodide inside the page, exactly as in the browser.

| File | Role |
|---|---|
| `src/main.cjs` | window, the privileged `app://` scheme that serves the bundle (with a CSP), IPC, quit/unsaved-changes handling |
| `src/preload.cjs` | sandboxed bridge: exposes `window.sfElectron` (`openFile`, `saveFile`, `quit`, `platform`) |
| `src/files.cjs` | native open/save; only paths the user chose in a dialog are honoured; atomic writes |
| `src/appPaths.cjs` | pure helpers: path resolution (no traversal), MIME types, dialog filters, CSP |
| `electron-builder.yml` | Windows `appx` (Store) + `zip`, macOS `dmg` (x64, arm64, unsigned), Linux `AppImage` + `deb` |
| `pnpm-workspace.yaml` | which dependencies may run install scripts (`allowBuilds`; pnpm >= 11) |
| `scripts/make-icons.mjs` | renders `assets/logo.svg` into the app icon and the Store tiles (`build/`, git-ignored) |
| `scripts/find-packaged-app.mjs` | finds the unpacked app `electron-builder` just built, for the packaged smoke test |
| `scripts/check_appx.py` | static checks of the Windows `.appx` against `electron-builder.yml` and `package.json` |
| `tests/` | `node --test`: no Electron needed |
| `e2e/` | Playwright launching the real app, from source or (with `GS_EXECUTABLE`) the packaged build |

## Develop

```
cd ../ts && pnpm run runtime --vendor vendor --fetch-pyodide-packages && pnpm build   # once
cd ../desktop && pnpm install && node node_modules/electron/install.js
pnpm start                    # GS_DEVTOOLS=1 opens the developer tools
pnpm test                     # unit + Electron smoke tests (from source)
pnpm dist                     # packages into dist/ (the Windows .appx needs Windows)
GS_EXECUTABLE=$(node scripts/find-packaged-app.mjs) pnpm test:e2e   # smoke-test what was packaged
python scripts/check_appx.py  # on Windows, after pnpm dist
```

Closing the window with unsaved changes asks "Discard your unsaved changes?" (a native dialog);
the page's Project -> Quit has already asked, so it quits without a second prompt.

## Microsoft Store

`electron-builder.yml` carries the identity of the existing listing (`PhilippVerpoort.GroupSelect`,
`CN=AF1537D8-...`, application id `groupselect2`). It must equal **Partner Center -> Product
identity**. The Store accepts a package only if its version is higher than the last one submitted
(the version is `package.json`'s, written `3.0.0.0`), and Microsoft signs the package, so nothing
needs signing on our side. `runFullTrust` is declared by electron-builder for Electron apps;
Partner Center asks for a justification for it at submission. The manifest's description is
`package.json`'s `description`, which is user-visible: keep it user-facing.

## Not done yet

See `../docs/open-issues.md`: `.gspr` file association, macOS signing and notarisation, a macOS
Edit menu (the native menu is hidden), installing the packages in CI, auto-update (the Store
updates its own package; the others do not).
