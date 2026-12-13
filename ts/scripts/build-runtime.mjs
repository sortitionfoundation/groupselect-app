#!/usr/bin/env node
/**
 * Assemble what the worker boots from, under `public/` (served at `/`):
 *
 *   public/manifest.json      the hash-pinned set the worker installs (see @sf/base-app `Manifest`)
 *   public/wheels/<sha12>/*.whl   our four wheels, plus any vendored pure-Python wheels, each in a
 *                                 content-hashed directory so a cached copy can never be stale
 *   public/pyodide-<version>/     the self-hosted Pyodide runtime (unless --cdn)
 *
 * Every URL in the manifest is relative to the manifest itself, so the bundle works at the
 * domain root, under a Pages subpath, or in an Electron protocol.
 *
 * Usage:
 *   node scripts/build-runtime.mjs [--vendor DIR] [--pyodide-packages DIR | --fetch-pyodide-packages] [--cdn]
 *
 *   --vendor DIR             extra pure-Python wheels to install first. Pyodide 314 does
 *                            NOT ship openpyxl, which the XLSX import/export needs, so put
 *                            `openpyxl` and `et_xmlfile` wheels here (see docs/web-ui.md).
 *   --pyodide-packages DIR   a Pyodide distribution's package files (numpy, pandas, ...);
 *                            copied next to the runtime so nothing is fetched at run time.
 *   --fetch-pyodide-packages download the needed Pyodide packages (numpy, pandas, ...) from the
 *                            Pyodide CDN, verified against the lock file's sha256. Used by CI.
 *   --cdn                    DEV ONLY: load Pyodide and its packages from the jsDelivr CDN
 *                            instead of self-hosting (a third-party origin; never ship this).
 */
import { spawnSync } from "node:child_process";
import { createHash } from "node:crypto";
import { cpSync, existsSync, mkdirSync, readFileSync, readdirSync, rmSync, writeFileSync } from "node:fs";
import { createRequire } from "node:module";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { fetchPackages } from "./pyodide-packages.mjs";

const here = dirname(fileURLToPath(import.meta.url));
const root = resolve(here, "..");
const workspace = resolve(root, "../..");
const pub = join(root, "public");

const args = process.argv.slice(2);
const flag = (name) => args.includes(`--${name}`);
const option = (name) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 ? resolve(args[i + 1]) : null;
};

/** Our wheels, in install order (dependencies first). */
const PROJECTS = [
  { dir: join(workspace, "base-app/python") },
  { dir: join(workspace, "datahandling") },
  { dir: join(workspace, "groupselect-lib") },
  { dir: join(workspace, "groupselect-app/python") },
];

const sha256 = (file) => createHash("sha256").update(readFileSync(file)).digest("hex");

/** Move `path` into `wheels/<sha12>/` and describe it for the manifest. */
function wheelEntry(file, path) {
  const [name, version] = file.split("-");
  const digest = sha256(path);
  const dir = join(pub, "wheels", digest.slice(0, 12));
  mkdirSync(dir, { recursive: true });
  cpSync(path, join(dir, file));
  rmSync(path);
  return { name: name.replaceAll("_", "-"), version, file, path: `${digest.slice(0, 12)}/${file}`, sha256: digest };
}

/** Pyodide packages the app needs; `packaging` is micropip's own dependency, listed to be safe. */
const CORE_PACKAGES = ["micropip", "packaging", "numpy", "pandas"];

rmSync(join(pub, "wheels"), { recursive: true, force: true });
mkdirSync(join(pub, "wheels"), { recursive: true });

const wheels = [];

const vendor = option("vendor");
if (vendor) {
  for (const f of readdirSync(vendor).filter((f) => f.endsWith(".whl")).sort()) {
    cpSync(join(vendor, f), join(pub, "wheels", f));
    wheels.push(wheelEntry(f, join(pub, "wheels", f)));
  }
}

for (const { dir } of PROJECTS) {
  const out = join(pub, ".build", dir.replaceAll("/", "_"));
  rmSync(out, { recursive: true, force: true });
  const r = spawnSync("uv", ["build", "--wheel", "--out-dir", out], { cwd: dir, stdio: ["ignore", "inherit", "inherit"] });
  if (r.status !== 0) throw new Error(`uv build failed in ${dir}`);
  const file = readdirSync(out).find((f) => f.endsWith(".whl"));
  cpSync(join(out, file), join(pub, "wheels", file));
  wheels.push(wheelEntry(file, join(pub, "wheels", file)));
}
rmSync(join(pub, ".build"), { recursive: true, force: true });

// -- Pyodide ---------------------------------------------------------------
const require_ = createRequire(join(workspace, "base-app/ts/packages/base-app/package.json"));
const pyodideDir = dirname(require_.resolve("pyodide/package.json"));
const pyodideVersion = JSON.parse(readFileSync(join(pyodideDir, "package.json"), "utf8")).version;

let indexURL;
if (flag("cdn")) {
  indexURL = `https://cdn.jsdelivr.net/pyodide/v${pyodideVersion}/full/`;
  console.warn("--cdn: Pyodide is loaded from jsDelivr. For development only.");
} else {
  const dirName = `pyodide-${pyodideVersion}`;
  indexURL = `${dirName}/`;
  const target = join(pub, dirName);
  rmSync(target, { recursive: true, force: true });
  rmSync(join(pub, "pyodide"), { recursive: true, force: true });
  mkdirSync(target, { recursive: true });
  for (const f of ["pyodide.mjs", "pyodide.asm.mjs", "pyodide.asm.wasm", "python_stdlib.zip", "pyodide-lock.json"]) {
    if (existsSync(join(pyodideDir, f))) cpSync(join(pyodideDir, f), join(target, f));
  }
  const packages = option("pyodide-packages");
  if (flag("fetch-pyodide-packages")) {
    const lock = JSON.parse(readFileSync(join(pyodideDir, "pyodide-lock.json"), "utf8"));
    const files = await fetchPackages({
      lock,
      names: CORE_PACKAGES,
      indexUrl: `https://cdn.jsdelivr.net/pyodide/v${pyodideVersion}/full/`,
      outDir: target,
    });
    console.log(`Fetched ${files.length} Pyodide packages: ${files.join(", ")}`);
  } else if (packages) {
    for (const f of readdirSync(packages)) cpSync(join(packages, f), join(target, f), { recursive: true });
  } else {
    console.warn("No --pyodide-packages: numpy and pandas are not self-hosted yet (the boot will fail until they are).");
  }
}

const ours = JSON.parse(
  readFileSync(join(root, "package.json"), "utf8"),
);
const manifest = {
  appVersion: ours.version,
  pyodideVersion,
  indexURL,
  wheelsUrl: "wheels/",
  // pandas pulls numpy, python-dateutil, pytz and six in through Pyodide's own lock file.
  corePackages: CORE_PACKAGES,
  wheels,
  entry: "groupselect_engine.api:registry",
  context: "groupselect_engine.api:make_context",
  warmup: "groupselect_engine.warmup:warmup",
};
mkdirSync(pub, { recursive: true });
writeFileSync(join(pub, "manifest.json"), JSON.stringify(manifest, null, 2) + "\n");
console.log(`public/manifest.json: ${wheels.length} wheels, Pyodide ${pyodideVersion} (${flag("cdn") ? "CDN" : "self-hosted"})`);
