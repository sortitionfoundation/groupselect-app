"use strict";
// Sandboxed preload: the only bridge between the page and the main process. It exposes the
// surface base-app's `ElectronBackend` expects (`SfElectronApi`) plus `quit`.
const { contextBridge, ipcRenderer } = require("electron");

contextBridge.exposeInMainWorld("sfElectron", {
  openFile: (req) => ipcRenderer.invoke("sf:open-file", req),
  saveFile: (req) => ipcRenderer.invoke("sf:save-file", req),
  quit: () => ipcRenderer.invoke("sf:quit"),
  platform: process.platform,
});
