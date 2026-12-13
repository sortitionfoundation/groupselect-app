import { mount } from "svelte";
import { createRpcClient, WorkerTransport } from "@sf/base-app";
import engineWorkerUrl from "@sf/base-app/worker?worker&url";
import type { Api } from "./api/methods";
import App from "./App.svelte";
import { GroupSelectApp } from "./state/app";

// Start the worker before anything else: the skeleton below is driven by the
// boot progress while Pyodide and pandas load, and the user reads the
// welcome text meanwhile.
//
// Everything is addressed relative to the page (`base: "./"`), so the same build works at the
// domain root, under `/groupselect-app/` on GitHub Pages, or in an Electron custom protocol.
function createEngineWorker(): Worker {
  // The manifest URL travels in the worker's name, not its URL: Vite's dev server rejects
  // extra query parameters on a worker URL.
  const manifest = new URL("manifest.json", document.baseURI).href;
  return new Worker(new URL(engineWorkerUrl, document.baseURI), { type: "module", name: `manifest:${manifest}` });
}

const client = createRpcClient<Api>({
  createTransport: () => new WorkerTransport(createEngineWorker()),
});
// In the Electron shell, quitting goes through the main process (the page has already asked
// about unsaved changes, so the window's own unload guard must be skipped).
const native = (window as unknown as { sfElectron?: { quit?: () => Promise<void> } }).sfElectron;
const app = new GroupSelectApp(client, { quit: native?.quit ? () => void native.quit!() : undefined });

mount(App, { target: document.getElementById("app")!, props: { app } });
