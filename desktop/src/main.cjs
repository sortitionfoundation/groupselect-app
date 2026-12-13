"use strict";
/**
 * Electron main process: serves the static GroupSelect bundle from a privileged `app://` scheme
 * (file:// would break wasm and worker loading), and gives the page native file dialogs.
 * There is no Python sidecar: the engine runs in Pyodide inside the page, as in the browser.
 */
const { app, BrowserWindow, Menu, dialog, ipcMain, protocol, shell } = require("electron");
const fs = require("node:fs");
const path = require("node:path");
const { Readable } = require("node:stream");
const { CSP, mimeFor, resolveAppPath } = require("./appPaths.cjs");
const { FileMemory, createFileApi } = require("./files.cjs");

const SCHEME = "app";
const ORIGIN = `${SCHEME}://groupselect`;

// Must run before `ready`.
protocol.registerSchemesAsPrivileged([
  { scheme: SCHEME, privileges: { standard: true, secure: true, supportFetchAPI: true, stream: true, corsEnabled: true } },
]);

/** Where the built bundle lives: next to the app when packaged, else `ts/dist` (or GS_SITE_DIR). */
function siteRoot() {
  if (process.env.GS_SITE_DIR) return path.resolve(process.env.GS_SITE_DIR);
  return app.isPackaged ? path.join(process.resourcesPath, "site") : path.join(__dirname, "..", "..", "ts", "dist");
}

function serveApp(root) {
  protocol.handle(SCHEME, async (request) => {
    const url = new URL(request.url);
    if (url.host !== "groupselect") return new Response("Not found", { status: 404 });
    const file = resolveAppPath(root, url.pathname);
    if (!file) return new Response("Forbidden", { status: 403 });
    try {
      const stat = await fs.promises.stat(file);
      if (!stat.isFile()) return new Response("Not found", { status: 404 });
      return new Response(Readable.toWeb(fs.createReadStream(file)), {
        headers: {
          "Content-Type": mimeFor(file),
          "Content-Length": String(stat.size),
          "Content-Security-Policy": CSP,
        },
      });
    } catch {
      return new Response("Not found", { status: 404 });
    }
  });
}

let mainWindow = null;
let quitting = false;

function createWindow() {
  const win = new BrowserWindow({
    width: 1280,
    height: 820,
    minWidth: 900,
    minHeight: 600,
    show: false,
    backgroundColor: "#ffffff",
    webPreferences: {
      preload: path.join(__dirname, "preload.cjs"),
      contextIsolation: true,
      sandbox: true,
      nodeIntegration: false,
      spellcheck: false,
    },
  });
  mainWindow = win;
  win.once("ready-to-show", () => win.show());
  win.on("closed", () => {
    mainWindow = null;
  });

  // The page's own menu bar replaces the native one, so web and desktop look identical.
  Menu.setApplicationMenu(null);

  // Never navigate away from the app; links to the web open in the system browser.
  win.webContents.on("will-navigate", (event, url) => {
    if (!url.startsWith(`${ORIGIN}/`)) event.preventDefault();
  });
  win.webContents.setWindowOpenHandler(({ url }) => {
    if (/^https?:\/\//.test(url)) void shell.openExternal(url);
    return { action: "deny" };
  });

  // The page's beforeunload guard blocks closing with unsaved changes; without this handler
  // Electron would refuse to close silently.
  win.webContents.on("will-prevent-unload", (event) => {
    const choice = dialog.showMessageBoxSync(win, {
      type: "question",
      buttons: ["Discard changes", "Cancel"],
      defaultId: 1,
      cancelId: 1,
      title: "Unsaved changes",
      message: "Discard your unsaved changes?",
    });
    if (choice === 0) event.preventDefault(); // ignore the guard: close anyway
  });

  if (process.env.GS_DEVTOOLS) win.webContents.openDevTools({ mode: "detach" });
  void win.loadURL(`${ORIGIN}/index.html`);
  return win;
}

/** IPC from our own page only. */
function trusted(event) {
  return (event.senderFrame?.url ?? "").startsWith(`${ORIGIN}/`);
}

function registerIpc() {
  const memory = new FileMemory(path.join(app.getPath("userData"), "files.json"));
  const files = createFileApi({ dialog, memory, defaultDir: () => app.getPath("documents") });
  const guarded = (fn) => async (event, req) => {
    if (!trusted(event)) throw new Error("Untrusted sender.");
    return fn(BrowserWindow.fromWebContents(event.sender), req);
  };
  ipcMain.handle("sf:open-file", guarded(files.openFile));
  ipcMain.handle("sf:save-file", guarded(files.saveFile));
  // The page has already asked about unsaved changes; skip the unload guard.
  ipcMain.handle("sf:quit", guarded(() => {
    quitting = true;
    mainWindow?.destroy();
    app.quit();
  }));
}

if (!app.requestSingleInstanceLock()) {
  app.quit();
} else {
  app.on("second-instance", () => {
    if (mainWindow) {
      if (mainWindow.isMinimized()) mainWindow.restore();
      mainWindow.focus();
    }
  });

  void app.whenReady().then(() => {
    serveApp(siteRoot());
    registerIpc();
    createWindow();
    app.on("activate", () => {
      if (BrowserWindow.getAllWindows().length === 0) createWindow();
    });
  });

  app.on("window-all-closed", () => {
    if (process.platform !== "darwin" || quitting) app.quit();
  });
}
