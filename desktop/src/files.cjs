"use strict";
/**
 * Native file access for the renderer (`window.sfElectron`, see base-app's `ElectronBackend`).
 *
 * A path sent by the renderer is only honoured if it was previously chosen through a native
 * dialog in this app ("known"): a compromised page cannot use these calls to read or overwrite
 * arbitrary files. The set persists in the user-data folder so "Open recent" keeps working.
 */
const fs = require("node:fs");
const path = require("node:path");
const { toElectronFilters } = require("./appPaths.cjs");

const MAX_KNOWN = 500;

/** Small JSON store: `{ known: string[], dirs: { [id]: string } }`. */
class FileMemory {
  constructor(file) {
    this.file = file;
    this.known = new Set();
    this.dirs = {};
    try {
      const data = JSON.parse(fs.readFileSync(file, "utf8"));
      this.known = new Set(Array.isArray(data.known) ? data.known : []);
      this.dirs = data.dirs && typeof data.dirs === "object" ? data.dirs : {};
    } catch {
      /* first run, or unreadable: start empty */
    }
  }

  remember(id, file) {
    this.known.delete(file);
    this.known.add(file); // most recent last
    while (this.known.size > MAX_KNOWN) this.known.delete(this.known.values().next().value);
    if (id) this.dirs[id] = path.dirname(file);
    try {
      fs.mkdirSync(path.dirname(this.file), { recursive: true });
      fs.writeFileSync(this.file, JSON.stringify({ known: [...this.known], dirs: this.dirs }));
    } catch {
      /* remembering is a convenience; never fail a save over it */
    }
  }

  isKnown(file) {
    return typeof file === "string" && this.known.has(file);
  }
}

/** Write via a temporary sibling and rename, so a crash cannot leave a half-written project. */
async function writeAtomically(file, bytes) {
  const tmp = `${file}.${process.pid}.tmp`;
  await fs.promises.writeFile(tmp, bytes);
  try {
    await fs.promises.rename(tmp, file);
  } catch (ex) {
    await fs.promises.rm(tmp, { force: true });
    throw ex;
  }
}

/** The two dialog-driven calls, with the Electron `dialog` injected (so they can be tested). */
function createFileApi({ dialog, memory, defaultDir }) {
  return {
    async openFile(win, req) {
      let file = req?.path;
      if (file !== undefined) {
        if (!memory.isKnown(file)) return null;
      } else {
        const r = await dialog.showOpenDialog(win, {
          properties: ["openFile"],
          filters: toElectronFilters(req?.filters),
          defaultPath: memory.dirs[req?.id] ?? defaultDir(),
        });
        if (r.canceled || !r.filePaths[0]) return null;
        file = r.filePaths[0];
      }
      let bytes;
      try {
        bytes = await fs.promises.readFile(file);
      } catch (ex) {
        if (ex.code === "ENOENT") return null; // e.g. a recent file that has since been deleted
        throw ex;
      }
      memory.remember(req?.id, file);
      return { name: path.basename(file), bytes: new Uint8Array(bytes), path: file };
    },

    async saveFile(win, req) {
      let file = memory.isKnown(req?.path) ? req.path : null;
      if (!file) {
        const r = await dialog.showSaveDialog(win, {
          defaultPath: path.join(memory.dirs[req?.id] ?? defaultDir(), String(req?.name ?? "untitled")),
          filters: toElectronFilters(req?.filters),
        });
        if (r.canceled || !r.filePath) return null;
        file = r.filePath;
      }
      await writeAtomically(file, Buffer.from(req.bytes));
      memory.remember(req?.id, file);
      return { name: path.basename(file), path: file };
    },
  };
}

module.exports = { FileMemory, createFileApi, writeAtomically };
