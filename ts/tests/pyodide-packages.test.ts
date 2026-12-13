import { createHash } from "node:crypto";
import { mkdtempSync, readdirSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { dirname, join, resolve } from "node:path";
import { createRequire } from "node:module";
import { describe, expect, it } from "vitest";
// @ts-expect-error plain ESM script without types
import { fetchPackages, resolveClosure } from "../scripts/pyodide-packages.mjs";

const sha = (b: Buffer | string) => createHash("sha256").update(b).digest("hex");

const lock = {
  packages: {
    pandas: { file_name: "pandas.whl", depends: ["numpy", "python-dateutil"], sha256: sha("pandas") },
    numpy: { file_name: "numpy.whl", depends: [], sha256: sha("numpy") },
    "python-dateutil": { file_name: "dateutil.whl", depends: ["six"], sha256: sha("dateutil") },
    six: { file_name: "six.whl", depends: [], sha256: sha("six") },
    unrelated: { file_name: "x.whl", depends: [], sha256: sha("x") },
  },
};

describe("resolveClosure", () => {
  it("includes transitive dependencies once and nothing else", () => {
    // Sorted by package key: numpy, pandas, python-dateutil, six.
    expect(resolveClosure(lock, ["pandas"]).map((e: any) => e.file_name)).toEqual([
      "numpy.whl",
      "pandas.whl",
      "dateutil.whl",
      "six.whl",
    ]);
  });

  it("rejects a package missing from the lock", () => {
    expect(() => resolveClosure(lock, ["nope"])).toThrow(/not in pyodide-lock/);
  });

  it("resolves the packages the app needs in the real lock file", () => {
    // Same resolution as scripts/build-runtime.mjs: pyodide as installed for @sf/base-app.
    const req = createRequire(resolve(__dirname, "../../../base-app/ts/packages/base-app/package.json"));
    const real = req(join(dirname(req.resolve("pyodide/package.json")), "pyodide-lock.json"));
    const names = resolveClosure(real, ["micropip", "packaging", "numpy", "pandas"]).map((e: any) => e.name);
    expect(names).toEqual(expect.arrayContaining(["micropip", "numpy", "pandas", "python-dateutil", "pytz", "six"]));
  });
});

describe("fetchPackages", () => {
  const ok = (text: string) => async () => ({ ok: true, status: 200, arrayBuffer: async () => Buffer.from(text) }) as any;

  it("writes verified files", async () => {
    const outDir = mkdtempSync(join(tmpdir(), "pyo-"));
    const urls: string[] = [];
    const files = await fetchPackages({
      lock,
      names: ["numpy"],
      indexUrl: "https://cdn.example/v1/full/",
      outDir,
      fetchImpl: async (u: string) => (urls.push(u), ok("numpy")()),
    });
    expect(files).toEqual(["numpy.whl"]);
    expect(urls).toEqual(["https://cdn.example/v1/full/numpy.whl"]);
    expect(readFileSync(join(outDir, "numpy.whl"), "utf8")).toBe("numpy");
  });

  it("refuses a file whose checksum differs from the lock", async () => {
    const outDir = mkdtempSync(join(tmpdir(), "pyo-"));
    await expect(
      fetchPackages({ lock, names: ["numpy"], indexUrl: "https://cdn.example/", outDir, fetchImpl: ok("tampered") }),
    ).rejects.toThrow(/Checksum mismatch/);
    expect(readdirSync(outDir)).toEqual([]);
  });

  it("fails on an HTTP error", async () => {
    const outDir = mkdtempSync(join(tmpdir(), "pyo-"));
    await expect(
      fetchPackages({ lock, names: ["numpy"], indexUrl: "https://cdn.example/", outDir, fetchImpl: async () => ({ ok: false, status: 404 }) as any }),
    ).rejects.toThrow(/404/);
  });
});
