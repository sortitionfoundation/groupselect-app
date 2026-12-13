/**
 * Pick the Pyodide-provided packages we need out of `pyodide-lock.json` and download them,
 * checking every file against the sha256 recorded in the lock. CI does this at build time so
 * the shipped site is fully self-hosted (no third-party origin, no run-time package fetch).
 */
import { createHash } from "node:crypto";
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";

/** `names` plus everything they transitively `depends` on, in the lock's own spelling. */
export function resolveClosure(lock, names) {
  const seen = new Set();
  const todo = [...names];
  while (todo.length) {
    const name = todo.pop();
    const key = name.toLowerCase().replaceAll("_", "-");
    if (seen.has(key)) continue;
    const entry = lock.packages[key] ?? lock.packages[name];
    if (!entry) throw new Error(`Package ${JSON.stringify(name)} is not in pyodide-lock.json.`);
    seen.add(key);
    todo.push(...(entry.depends ?? []));
  }
  return [...seen].sort().map((k) => lock.packages[k]);
}

/** Download the closure's files into `outDir`; throws on any checksum mismatch. */
export async function fetchPackages({ lock, names, indexUrl, outDir, fetchImpl = fetch }) {
  mkdirSync(outDir, { recursive: true });
  const entries = resolveClosure(lock, names);
  for (const e of entries) {
    const url = new URL(e.file_name, indexUrl).href;
    const res = await fetchImpl(url);
    if (!res.ok) throw new Error(`Could not fetch ${url} (${res.status}).`);
    const bytes = Buffer.from(await res.arrayBuffer());
    const digest = createHash("sha256").update(bytes).digest("hex");
    if (digest !== e.sha256) throw new Error(`Checksum mismatch for ${e.file_name}: got ${digest}, lock says ${e.sha256}.`);
    writeFileSync(join(outDir, e.file_name), bytes);
  }
  return entries.map((e) => e.file_name);
}
