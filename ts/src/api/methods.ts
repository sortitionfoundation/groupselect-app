/**
 * The typed RPC surface of `groupselect_engine`. `apiKeys`/`viewKeys` feed
 * the drift test against the committed `schema/api.json`.
 */
import type { ApiMap, Mutation } from "@sf/base-app";
import type {
  ExampleCatalog,
  ExportFile,
  ExportFormat,
  ExportSelection,
  FieldModeName,
  FileConfig,
  ImportedInfo,
  RunResult,
  SettingKey,
  UploadResult,
} from "./types";

type Rev = { rev?: number | null };
type Empty = Record<string, never>;
type Mut<R = Empty> = Mutation<R>;

export interface Api extends ApiMap {
  "allocation.run": { params: { setup_id?: number | null } & Rev; result: Mut<RunResult> };
  "app.ping": { params: Empty; result: { ok: boolean; rev: number } };
  "export.repeat": { params: Empty; result: Mut<ExportFile> };
  "export.run": {
    params: { format: ExportFormat; selection?: ExportSelection; csv_sep?: string; csv_quote?: string } & Rev;
    result: Mut<ExportFile>;
  };
  "fields.move": {
    params: { field_id: number; mode: FieldModeName; index?: number | null } & Rev;
    result: Mut;
  };
  "generate.addManual": { params: { participant: number; group: number } & Rev; result: Mut };
  "generate.removeManual": { params: { participant: number } & Rev; result: Mut };
  "generate.setPareto": { params: { field_id: number; prob: number } & Rev; result: Mut };
  "generate.setSettings": {
    params: { changes: Partial<Record<SettingKey, number | string>> } & Rev;
    result: Mut;
  };
  "importing.commit": {
    params: { file_token: string; columns: Array<{ index: number; name: string | null }>; config?: FileConfig };
    result: Mut<ImportedInfo>;
  };
  "importing.detectHeadings": {
    params: { file_token: string; row: number; columns: number[]; config?: FileConfig };
    result: { names: Array<{ index: number; name: string | null }> };
  };
  "importing.exampleCatalog": { params: Empty; result: ExampleCatalog };
  "importing.loadExample": {
    params: { kind?: "default" | "predefined" | "synthetic"; name?: string | null; n?: number | null };
    result: Mut<ImportedInfo>;
  };
  "importing.release": { params: { file_token: string }; result: Empty };
  "importing.update": { params: { file_token?: string | null }; result: Mut<ImportedInfo> };
  "importing.upload": { params: { file_name: string; bytes: Uint8Array }; result: UploadResult };
  "participants.disableColumn": { params: { field_id: number } & Rev; result: Mut };
  "participants.renameColumn": { params: { field_id: number; name: string | null } & Rev; result: Mut };
  "participants.resetTerms": { params: { field_id: number } & Rev; result: Mut };
  "participants.setTerm": { params: { field_id: number; found: string; used: string } & Rev; result: Mut };
  "participants.tooltip": { params: { row_position: number }; result: { text?: string; [k: string]: unknown } };
  "project.close": { params: Empty; result: Mut };
  "project.new": { params: Empty; result: Mut };
  "project.open": {
    params: { bytes: Uint8Array; file_name?: string | null; dirty?: boolean };
    result: Mut<{ file_name: string | null; schema_version: number }>;
  };
  "project.save": {
    params: { file_name?: string | null };
    result: Mut<{ bytes: Uint8Array; file_name: string; mime: string }>;
  };
  "project.snapshot": { params: Empty; result: { bytes: Uint8Array } };
  "results.delete": { params: { setup_id: number; allocation_id?: number | null } & Rev; result: Mut };
  "results.moveParticipant": {
    params: {
      setup_id: number;
      allocation_id: number;
      from_group: number;
      from_row: number;
      to_group: number;
      to_row: number;
    } & Rev;
    result: Mut<{ participant: number; to_group: number; to_row: number }>;
  };
  "results.rename": {
    params: { setup_id: number; name: string; allocation_id?: number | null } & Rev;
    result: Mut;
  };
  "results.select": { params: { setup_id?: number | null; allocation_id?: number | null }; result: Mut };
  "views.fetch": { params: { requests: unknown[] }; result: unknown };
}

/** Every method name, as an object so TypeScript checks completeness. */
export const apiKeys = {
  "allocation.run": true,
  "app.ping": true,
  "export.repeat": true,
  "export.run": true,
  "fields.move": true,
  "generate.addManual": true,
  "generate.removeManual": true,
  "generate.setPareto": true,
  "generate.setSettings": true,
  "importing.commit": true,
  "importing.detectHeadings": true,
  "importing.exampleCatalog": true,
  "importing.loadExample": true,
  "importing.release": true,
  "importing.update": true,
  "importing.upload": true,
  "participants.disableColumn": true,
  "participants.renameColumn": true,
  "participants.resetTerms": true,
  "participants.setTerm": true,
  "participants.tooltip": true,
  "project.close": true,
  "project.new": true,
  "project.open": true,
  "project.save": true,
  "project.snapshot": true,
  "results.delete": true,
  "results.moveParticipant": true,
  "results.rename": true,
  "results.select": true,
  "views.fetch": true,
} satisfies Record<keyof Api, true>;

export const viewKeys = {
  "app.status": true,
  "export.tree": true,
  "fields.usage": true,
  "generate.manuals": true,
  "generate.settings": true,
  "import.preview": true,
  "participants.fields": true,
  "participants.meta": true,
  "participants.page": true,
  "participants.terms": true,
  "results.grid": true,
  "results.summary": true,
  "results.tree": true,
} as const;
