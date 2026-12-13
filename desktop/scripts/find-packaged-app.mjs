#!/usr/bin/env node
/**
 * Print the path of the unpacked, packaged app executable that `electron-builder` just built
 * for this OS and architecture (under dist/), so the smoke test can launch the real thing.
 * Exits non-zero if it cannot find one.
 */
import { existsSync, readdirSync, statSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";

const dist = resolve(dirname(fileURLToPath(import.meta.url)), "..", "dist");

/** Candidate executables for this platform, most specific first. */
function candidates() {
  switch (process.platform) {
    case "win32":
      return [join(dist, "win-unpacked", "GroupSelect.exe")];
    case "darwin": {
      // electron-builder names the folder by arch: `mac` (x64) or `mac-arm64`.
      const dirs = process.arch === "arm64" ? ["mac-arm64", "mac"] : ["mac", "mac-arm64"];
      return dirs.map((d) => join(dist, d, "GroupSelect.app", "Contents", "MacOS", "GroupSelect"));
    }
    default: {
      const dir = join(dist, "linux-unpacked");
      // The executable is named after the product (or the package); take the first match.
      const names = ["GroupSelect", "groupselect", "groupselect-desktop"];
      const listed = existsSync(dir) ? readdirSync(dir) : [];
      const extra = listed.filter((f) => /^group-?select/i.test(f) && statSync(join(dir, f)).isFile());
      return [...names, ...extra].map((n) => join(dir, n));
    }
  }
}

const found = candidates().find((f) => existsSync(f) && statSync(f).isFile());
if (!found) {
  console.error(`No packaged app found under ${dist}. Tried:\n  ${candidates().join("\n  ")}`);
  process.exit(1);
}
console.log(found);
