import { FileService, RecentFiles, type FileBackend, type OpenRequest, type OpenedFile, type SaveRequest, type SavedFile } from "@sf/base-app";
import type { AppOptions } from "../../src/state/app";

/** An in-memory stand-in for the user's disk and file pickers. */
export class MemoryBackend implements FileBackend {
  readonly kind = "browser" as const;
  /** What the next `open` returns (`null` = the user cancels). */
  nextOpen: OpenedFile | null = null;
  /** `false` makes the next `save` a cancelled picker. */
  allowSave = true;
  saved: Array<{ name: string; bytes: Uint8Array; mime: string; saveAs?: boolean }> = [];
  opens: OpenRequest[] = [];

  async open(req: OpenRequest): Promise<OpenedFile | null> {
    this.opens.push(req);
    const f = this.nextOpen;
    this.nextOpen = null;
    return f;
  }
  async save(req: SaveRequest): Promise<SavedFile | null> {
    if (!this.allowSave) return null;
    this.saved.push({ name: req.name, bytes: req.bytes, mime: req.mime, saveAs: req.saveAs });
    return { name: req.name, target: null };
  }
}

class MemoryStorage implements Storage {
  private m = new Map<string, string>();
  get length(): number { return this.m.size; }
  clear(): void { this.m.clear(); }
  getItem(k: string): string | null { return this.m.get(k) ?? null; }
  key(i: number): string | null { return [...this.m.keys()][i] ?? null; }
  removeItem(k: string): void { this.m.delete(k); }
  setItem(k: string, v: string): void { this.m.set(k, v); }
}

export function fakeFiles(backend = new MemoryBackend()): AppOptions & { backend: MemoryBackend; quit: () => void; quits: number } {
  const state = { quits: 0 };
  const files = new FileService(backend, new RecentFiles("t.recent", new MemoryStorage()));
  const dataFiles = new FileService(backend, new RecentFiles("t.data", new MemoryStorage()));
  return {
    files,
    dataFiles,
    backend,
    quit: () => state.quits++,
    get quits() {
      return state.quits;
    },
  };
}
