/** View models and method results of `groupselect_engine` (see `schema/api.json`). */
import type { AppStatus, Mutation, View } from "@sf/base-app";

export type { AppStatus };

export interface FieldRef {
  field_id: number;
  name: string;
  excel: string;
}

export interface Option {
  value: string;
  label: string;
}

// -- Participants ---------------------------------------------------------

export interface ParticipantsMeta extends View {
  hasData: boolean;
  title: string | null;
  kind: string | null;
  nRows: number;
  columns: FieldRef[];
  dataToken: string | null;
}

/** A window of cells, column-major (`cells[c][r]`). */
export interface Window {
  row0: number;
  rowLabels: string[];
  cols: number[];
  cells: Array<Array<string | null>>;
}

export interface ParticipantsPage extends View, Window {
  dataToken: string;
}

export interface ParticipantsFields extends View {
  fields: FieldRef[];
}

export interface TermRow {
  found: string;
  used: string;
}

export interface ParticipantsTerms extends View, FieldRef {
  terms: TermRow[];
}

// -- Generate -------------------------------------------------------------

export interface FieldModeList {
  mode: FieldModeName;
  label: string;
  tooltip: string;
  fields: FieldRef[];
}
export type FieldModeName = "Ignore" | "Keep" | "Label" | "Diversify" | "Cluster";

export interface FieldsUsage extends View {
  modes: FieldModeList[];
}

export type AlgorithmName = "Legacy" | "DREAM" | "HERMES";
export type SettingKey =
  | "n_part_per_group"
  | "n_allocations"
  | "n_attempts"
  | "seed"
  | "algorithm"
  | "pareto_prob"
  | "swap_rounds"
  | "cluster_tables";

export interface GenerateSettings extends View {
  hasData: boolean;
  nParticipants: number;
  nGroups: number | null;
  settings: {
    n_part_per_group: number;
    n_allocations: number;
    n_attempts: number;
    seed: number;
    algorithm: AlgorithmName;
    pareto_prob: number;
    swap_rounds: number;
    cluster_tables: number;
  };
  algorithms: Array<{ name: AlgorithmName; used: SettingKey[] | string[] }>;
  sliders: Array<{ field_id: number; name: string; prob: number }>;
  paretoMax: number;
  setupTargets: Array<{ setup_id: number; name: string }>;
  canRun: boolean;
}

export interface GenerateManuals extends View {
  manuals: Array<{ participant: number; text: string; group: number }>;
  allocatables: Array<{ participant: number; label: string }>;
  groups: Array<{ group: number; label: string }>;
}

// -- Results --------------------------------------------------------------

export interface NamedRound {
  allocation_id: number;
  name: string;
}
export interface NamedSetup {
  setup_id: number;
  name: string;
  allocations: NamedRound[];
}

export interface ResultsTree extends View {
  setups: NamedSetup[];
  selected: { setup_id: number; allocation_id: number | null } | null;
}

export interface ResultsGrid extends View {
  setup_id: number;
  allocation_id: number;
  groups: Array<{ index: number; title: string; size: number; statsBlock: string }>;
  rows: number;
  /** `cells[group][row]` -> participant label (`null` pads short groups). */
  cells: Array<Array<string | null>>;
  overallBlock: string;
  diversityBlock: string;
  dropTargets: Array<{ group: number; maxRow: number }>;
}

export interface SetupSummary extends View {
  setup_id: number;
  name: string;
  empty: boolean;
  columns: Array<{ allocation_id: number | null; title: string }>;
  statsRow: string[];
  metricsRow: string[];
}

// -- Export ---------------------------------------------------------------

/** `setups` maps `setup_id` (as a string key) to a scope. */
export type SetupScope = "all" | "summary_only" | number[];
export interface ExportSelection {
  raw_data: boolean;
  mapped_data: boolean;
  terminology: boolean;
  all_results: boolean;
  setups: Record<string, SetupScope>;
}
export interface ExportSettings {
  format: ExportFormat;
  csv_sep: string;
  csv_quote: string;
  selection: ExportSelection;
}
export type ExportFormat = "xlsx" | "csv";

export interface ExportTree extends View {
  hasData: boolean;
  setups: NamedSetup[];
  settings: ExportSettings | null;
  defaults: { xlsx: ExportSelection; csv: ExportSelection };
  sepOptions: Option[];
  quoteOptions: Option[];
}

// -- Importing ------------------------------------------------------------

export interface FileConfig {
  first?: number | null;
  last?: number | null;
  sheet_name?: string | number | null;
  sep?: string | null;
  quotechar?: string | null;
  decimal?: string | null;
  [key: string]: unknown;
}

export interface ImportPreview extends View, Window {
  file_token: string;
  fileName: string;
  fileType: string;
  sheets: string[] | null;
  config: FileConfig;
  sepOptions: Option[];
  quoteOptions: Option[];
  nRows: number;
  nColumns: number;
  columns: Array<{ index: number; excel: string }>;
  suggested: { first: number; last: number };
  dataToken: string;
}

export interface UploadResult {
  file_token: string;
  fileName: string;
  fileType: string;
  sheets: string[] | null;
  size: number;
}

export interface ExampleCatalog {
  default: string;
  predefined: string[];
  synthetic: number[];
}

export interface ImportedInfo {
  title: string;
  rows: number;
  columns: number;
  resultsCleared: boolean;
}

export interface RunResult {
  setup_id: number;
  allocation_ids: number[];
  diversity: string;
  meeting: string;
}

export interface ExportFile {
  fileName: string;
  mime: string;
  bytes: Uint8Array;
}

export type { Mutation };
