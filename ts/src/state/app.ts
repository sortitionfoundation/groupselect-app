/**
 * The page-side controller: owns the RPC client, the stores and every
 * user-level action (project lifecycle, import, export, generate). It holds
 * no domain state; Python does, and views mirror it (`ViewStore`).
 */
import { writable, type Readable } from "svelte/store";
import {
  Busy,
  Dialogs,
  FileService,
  RecentFiles,
  RpcError,
  ViewStore,
  statusStore,
  type AppStatus,
  type CallOpts,
  type FileFilter,
  type RpcClient,
  type View,
  type ViewsFetchResult,
} from "@sf/base-app";
import type { Api, apiKeys } from "../api/methods";
import type {
  ExampleCatalog,
  ExportFile,
  ExportFormat,
  ExportSelection,
  ExportTree,
  FileConfig,
  ParticipantsMeta,
  RunResult,
  UploadResult,
} from "../api/types";

export type TabId = "participants" | "generate" | "results";

export type Modal =
  | { kind: "import"; upload: UploadResult }
  | { kind: "export"; tree: ExportTree }
  | { kind: "manual" }
  | { kind: "advanced" }
  | { kind: "about" }
  | {
      kind: "prompt";
      title: string;
      label: string;
      initial: string;
      confirmLabel: string;
      /** Whether an empty answer is accepted. */
      allowEmpty: boolean;
      resolve: (value: string | null) => void;
    };

export const PROJECT_FILTER: FileFilter = {
  description: "GroupSelect project",
  extensions: [".gspr"],
  mime: "application/gzip",
};
export const DATA_FILTERS: FileFilter[] = [
  {
    description: "Excel spreadsheets and delimiter-separated text files",
    extensions: [".xlsx", ".xls", ".csv", ".tsv", ".ssv"],
  },
];
const EXPORT_FILTERS: Record<ExportFormat, FileFilter> = {
  xlsx: {
    description: "Excel workbook",
    extensions: [".xlsx"],
    mime: "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
  },
  csv: { description: "CSV file", extensions: [".csv"], mime: "text/csv" },
};

/** Methods taking `rev`: sent with the revision this screen has seen. */
const REV_CHECKED: ReadonlySet<string> = new Set([
  "allocation.run",
  "export.run",
  "fields.move",
  "generate.addManual",
  "generate.removeManual",
  "generate.setPareto",
  "generate.setSettings",
  "participants.disableColumn",
  "participants.renameColumn",
  "participants.resetTerms",
  "participants.setTerm",
  "results.delete",
  "results.moveParticipant",
  "results.rename",
]);

type Method = keyof typeof apiKeys;
type MutKey = {
  [M in Method]: Api[M]["result"] extends { views: unknown; result: unknown } ? M : never;
}[Method];
type MutResult<M extends Method> = Api[M]["result"] extends { result: infer R } ? R : never;
type MutParams<M extends Method> = Omit<Api[M]["params"], "rev">;

export interface AppOptions {
  /** Project files: open/save/recent. */
  files?: FileService;
  /** Data files (import / export): kept apart so they never move the project's save target. */
  dataFiles?: FileService;
  quit?: () => void;
}

export class GroupSelectApp {
  readonly views: ViewStore;
  readonly busy = new Busy();
  readonly dialogs = new Dialogs();
  readonly files: FileService;
  readonly dataFiles: FileService;
  readonly status: Readable<AppStatus | null>;
  readonly activeTab = writable<TabId>("participants");
  readonly modal = writable<Modal | null>(null);
  readonly catalog = writable<ExampleCatalog | null>(null);

  private chain: Promise<unknown> = Promise.resolve();
  private readonly quitFn: () => void;

  constructor(
    readonly client: RpcClient<Api>,
    opts: AppOptions = {},
  ) {
    this.views = new ViewStore(client, { restarts: client.restarts });
    this.files = opts.files ?? new FileService();
    this.dataFiles =
      opts.dataFiles ?? new FileService(this.files.backend, new RecentFiles("groupselect.data-files"));
    this.status = statusStore(this.views);
    this.quitFn = opts.quit ?? (() => window.close());
    void this.loadCatalog();
  }

  // -- plumbing ---------------------------------------------------------

  get currentStatus(): AppStatus | null {
    return this.views.peek<AppStatus>("app.status");
  }
  private get dirty(): boolean {
    return Boolean(this.currentStatus?.dirty);
  }

  /** Run `work` after every earlier mutation: each reads the `rev` it must carry when it starts. */
  serial<T>(work: () => Promise<T>): Promise<T> {
    const run = this.chain.then(work, work);
    this.chain = run.catch(() => undefined);
    return run;
  }

  /** Call a mutating method; resolves with its own result. */
  mutate<M extends MutKey>(method: M, params: MutParams<M>, opts?: CallOpts): Promise<MutResult<M>> {
    return this.serial(() => {
      const withRev = REV_CHECKED.has(method) ? { ...params, rev: this.views.currentRev() } : params;
      return this.views.mutate<MutResult<M>>(method, withRev, opts);
    });
  }

  /** A view that is not kept in the cache (windows of big tables). */
  async fetchView<V extends View>(key: string, params: Record<string, unknown>): Promise<V> {
    const res = (await this.client.call("views.fetch", {
      requests: [{ key, params, ref: "v" }],
    })) as ViewsFetchResult;
    const r = res.views["v"];
    if (!r) throw new Error(`The engine did not answer for "${key}".`);
    if (!r.ok) throw new RpcError({ kind: r.error.kind, message: r.error.message, data: r.error.data });
    return r.view as V;
  }

  /** Report failures to the user; resolves `undefined` instead of throwing. */
  async guard<T>(work: () => Promise<T>, title?: string): Promise<T | undefined> {
    try {
      return await work();
    } catch (ex) {
      if (ex instanceof RpcError && ex.kind === "cancelled") return undefined;
      if (ex instanceof RpcError && ex.kind === "conflict") {
        this.dialogs.toast("The data changed in the meantime and was refreshed. Please try again.", "error");
        return undefined;
      }
      void this.dialogs.error(ex, title);
      return undefined;
    }
  }

  private async loadCatalog(): Promise<void> {
    try {
      await this.client.ready;
      this.catalog.set(await this.client.call("importing.exampleCatalog", {}));
    } catch {
      /* the menu simply offers no examples */
    }
  }

  prompt(opts: {
    title: string;
    label: string;
    initial?: string;
    confirmLabel?: string;
    allowEmpty?: boolean;
  }): Promise<string | null> {
    return new Promise((resolve) => {
      this.modal.set({
        kind: "prompt",
        title: opts.title,
        label: opts.label,
        initial: opts.initial ?? "",
        confirmLabel: opts.confirmLabel ?? "OK",
        allowEmpty: opts.allowEmpty ?? false,
        resolve: (v) => {
          this.modal.set(null);
          resolve(v);
        },
      });
    });
  }

  closeModal(): void {
    this.modal.update((m) => (m?.kind === "prompt" ? m : null));
  }

  async inform(title: string, message: string): Promise<void> {
    await this.dialogs.confirm({
      title,
      message,
      buttons: [{ id: "ok", label: "OK", variant: "primary" }],
      cancelId: "ok",
    });
  }

  // -- project lifecycle ---------------------------------------------------

  /** Offer to save unsaved changes; resolves whether the caller may go on. */
  async confirmDiscard(action = "Discard"): Promise<boolean> {
    if (!this.dirty) return true;
    const choice = await this.dialogs.confirmUnsaved("The current project", action);
    if (choice === "cancel") return false;
    if (choice === "save") return (await this.saveProject()) === true;
    return true;
  }

  async newProject(): Promise<void> {
    if (!(await this.confirmDiscard())) return;
    await this.guard(async () => {
      await this.mutate("project.new", {});
      this.files.resetTarget();
      this.activeTab.set("participants");
    });
  }

  async openProject(): Promise<void> {
    if (!(await this.confirmDiscard())) return;
    await this.guard(async () => {
      const file = await this.files.open({ filters: [PROJECT_FILTER], id: "project" }, true);
      if (file) await this.loadProject(file.name, file.bytes);
    }, "Could not open the project");
  }

  async openRecent(ref: string): Promise<void> {
    if (!(await this.confirmDiscard())) return;
    await this.guard(async () => {
      const file = await this.files.reopen(ref);
      if (!file) {
        this.dialogs.toast("That file could not be opened any more.", "error");
        return;
      }
      await this.loadProject(file.name, file.bytes);
    }, "Could not open the project");
  }

  /** Open already-read project bytes (also used by the host bridge). */
  async loadProject(name: string, bytes: Uint8Array): Promise<void> {
    await this.mutate("project.open", { bytes, file_name: name });
    this.activeTab.set("participants");
  }

  /** Save the project; resolves `true` once it is on disk (`false` = cancelled or failed). */
  async saveProject(saveAs = false): Promise<boolean> {
    const done = await this.guard(async () => {
      const status = this.currentStatus;
      // `project.save` marks the project clean and takes the name at once, so
      // it only runs after the file is really written: a cancelled picker
      // must not look like a save.
      const { bytes } = await this.client.call("project.snapshot", {});
      const saved = await this.files.save(
        {
          name: status?.file_name ?? "Untitled.gspr",
          bytes,
          mime: PROJECT_FILTER.mime!,
          filters: [PROJECT_FILTER],
          id: "project",
          saveAs,
        },
        true,
      );
      if (!saved) return false;
      await this.mutate("project.save", { file_name: saved.name });
      return true;
    }, "Could not save the project");
    return done === true;
  }

  async closeProject(): Promise<void> {
    if (!(await this.confirmDiscard())) return;
    await this.guard(async () => {
      await this.mutate("project.close", {});
      this.files.resetTarget();
    });
  }

  async quit(): Promise<void> {
    if (!(await this.confirmDiscard())) return;
    this.quitFn();
  }

  // -- importing -----------------------------------------------------------

  /** Pick a data file and open the import preview. */
  async importFile(): Promise<void> {
    await this.guard(async () => {
      const file = await this.dataFiles.open({ filters: DATA_FILTERS, id: "data" });
      if (!file) return;
      const upload = await this.busy.run("Reading the file", () =>
        this.client.call("importing.upload", { file_name: file.name, bytes: file.bytes }),
      );
      this.modal.set({ kind: "import", upload });
    }, "Could not read the file");
  }

  async commitImport(
    fileToken: string,
    columns: Array<{ index: number; name: string | null }>,
    config: FileConfig,
  ): Promise<boolean> {
    const info = await this.guard(
      () =>
        this.busy.run("Importing data", () =>
          this.mutate("importing.commit", { file_token: fileToken, columns, config }),
        ),
      "Could not import the data",
    );
    if (!info) return false;
    this.modal.set(null);
    this.reportImport(info.rows, info.resultsCleared);
    // The uploaded copy is only needed while the dialog is open.
    void this.client.call("importing.release", { file_token: fileToken }).catch(() => undefined);
    return true;
  }

  async cancelImport(fileToken: string): Promise<void> {
    this.modal.set(null);
    try {
      await this.client.call("importing.release", { file_token: fileToken });
    } catch {
      /* it is only a cache entry */
    }
  }

  /** "Update import": re-read the same source (a file is picked again). */
  async updateImport(): Promise<void> {
    await this.guard(async () => {
      const meta = await this.views.load<ParticipantsMeta>("participants.meta");
      let token: string | null = null;
      if (meta.kind === "file") {
        const file = await this.dataFiles.open({ filters: DATA_FILTERS, id: "data" });
        if (!file) return;
        const up = await this.client.call("importing.upload", { file_name: file.name, bytes: file.bytes });
        token = up.file_token;
      }
      const info = await this.busy.run("Updating the data", () =>
        this.mutate("importing.update", { file_token: token }),
      );
      this.reportImport(info.rows, info.resultsCleared);
    }, "Could not update the data");
  }

  async loadExample(kind: "default" | "predefined" | "synthetic", arg?: string | number): Promise<void> {
    await this.guard(async () => {
      const params =
        kind === "predefined"
          ? { kind, name: String(arg) }
          : kind === "synthetic"
            ? { kind, n: Number(arg) }
            : { kind };
      const info = await this.busy.run("Loading the example", () => this.mutate("importing.loadExample", params));
      this.reportImport(info.rows, info.resultsCleared);
    }, "Could not load the example");
  }

  private reportImport(rows: number, cleared: boolean): void {
    this.dialogs.toast(
      `Imported ${rows} participants.${cleared ? " Earlier results were removed, as they referred to the old data." : ""}`,
    );
    this.activeTab.set("participants");
  }

  // -- exporting -----------------------------------------------------------

  async exportAs(): Promise<void> {
    await this.guard(async () => {
      const tree = await this.views.load<ExportTree>("export.tree");
      this.modal.set({ kind: "export", tree });
    });
  }

  async runExport(
    format: ExportFormat,
    selection: ExportSelection,
    csv_sep: string,
    csv_quote: string,
  ): Promise<boolean> {
    const file = await this.guard(
      () =>
        this.busy.run("Exporting data", () =>
          this.mutate("export.run", { format, selection, csv_sep, csv_quote }),
        ),
      "An error occurred during export",
    );
    if (!file) return false;
    this.modal.set(null);
    await this.deliver(file, format);
    return true;
  }

  async exportRepeat(): Promise<void> {
    const file = await this.guard(
      () => this.busy.run("Exporting data", () => this.mutate("export.repeat", {})),
      "An error occurred during export",
    );
    if (!file) return;
    const settings = this.views.peek<ExportTree>("export.tree")?.settings;
    await this.deliver(file, settings?.format ?? (file.fileName.endsWith(".csv") ? "csv" : "xlsx"));
  }

  private async deliver(file: ExportFile, format: ExportFormat): Promise<void> {
    await this.guard(async () => {
      await this.dataFiles.save({
        name: file.fileName,
        bytes: file.bytes,
        mime: file.mime,
        filters: [EXPORT_FILTERS[format]],
        id: "export",
        saveAs: true,
      });
    }, "Could not save the file");
  }

  // -- generating ------------------------------------------------------------

  /** Run the allocation behind a cancellable busy panel. */
  async generate(setupId: number | null): Promise<void> {
    let cancelled = false;
    const result = await this.guard(
      () =>
        this.busy.run(
          "Generating groups",
          async (h) => {
            try {
              return await this.mutate(
                "allocation.run",
                { setup_id: setupId },
                {
                  wantProgress: true,
                  timeoutMs: Infinity,
                  signal: h.signal,
                  onProgress: h.progress,
                  rehydrateFileName: this.currentStatus?.file_name ?? null,
                },
              );
            } catch (ex) {
              cancelled = ex instanceof RpcError && ex.kind === "cancelled";
              throw ex;
            }
          },
          { cancellable: true },
        ),
      "An error occurred during allocation",
    );
    if (!result) {
      if (cancelled) this.dialogs.toast("Generation cancelled. Nothing was changed.");
      return;
    }
    await this.inform(
      "Groups generated",
      `Diversity score: ${result.diversity}\nMeeting score: ${result.meeting}`,
    );
  }
}

export type { RunResult };
