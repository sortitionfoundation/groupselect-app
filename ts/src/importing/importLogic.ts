/** Pure helpers of the import dialog. */
import type { FileConfig } from "../api/types";

/** The settings that change how a sheet is *parsed* (first/last never do). */
export function previewConfig(
  base: FileConfig | undefined,
  chosen: { sheet: string | number; sep: string; quote: string },
): FileConfig {
  const cfg: FileConfig = {};
  if (base?.decimal != null) cfg.decimal = base.decimal;
  cfg.sheet_name = chosen.sheet;
  cfg.sep = chosen.sep;
  cfg.quotechar = chosen.quote;
  return cfg;
}

/** Keep `1 <= first <= last <= n`, moving the *other* bound when needed. */
export function clampRows(
  first: number,
  last: number,
  n: number,
  changed: "first" | "last",
): { first: number; last: number } {
  const clamp = (v: number): number => Math.max(1, Math.min(n, Number.isFinite(v) ? Math.round(v) : 1));
  let f = clamp(first);
  let l = clamp(last);
  if (changed === "first" && f > l) l = f;
  if (changed === "last" && l < f) f = l;
  return { first: f, last: l };
}

export function defaultNames(found: Array<{ index: number; name: string | null }>): Record<number, string> {
  const out: Record<number, string> = {};
  for (const n of found) if (n.name) out[n.index] = n.name;
  return out;
}

/** What `importing.commit` takes: the kept columns with their (optional) names. */
export function commitColumns(
  chosen: Array<{ index: number }>,
  names: Record<number, string | undefined>,
): Array<{ index: number; name: string | null }> {
  return chosen.map((c) => ({ index: c.index, name: names[c.index]?.trim() || null }));
}
