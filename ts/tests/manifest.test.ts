import { createHash } from "node:crypto";
import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { validateManifest } from "@sf/base-app";

const file = resolve(__dirname, "../public/manifest.json");

// Only meaningful after `pnpm runtime`; the CI job that builds the runtime runs it.
describe.skipIf(!existsSync(file))("generated manifest", () => {
  it("is what the worker accepts and names the engine's entry points", () => {
    const m = validateManifest(JSON.parse(readFileSync(file, "utf8")));
    expect(m.entry).toBe("groupselect_engine.api:registry");
    expect(m.context).toBe("groupselect_engine.api:make_context");
    expect(m.warmup).toBe("groupselect_engine.warmup:warmup");
    expect(m.wheels.map((w) => w.name).slice(-4)).toEqual(["sf-base-app", "datahandling", "groupselect", "groupselect-engine"]);
    expect(m.wheels.every((w) => /^[0-9a-f]{64}$/.test(w.sha256))).toBe(true);
  });

  it("uses hashed wheel paths that exist on disk and match their sha256", () => {
    const m = validateManifest(JSON.parse(readFileSync(file, "utf8")));
    for (const w of m.wheels) {
      expect(w.path).toBe(`${w.sha256.slice(0, 12)}/${w.file}`);
      const onDisk = resolve(__dirname, "../public", m.wheelsUrl, w.path!);
      expect(createHash("sha256").update(readFileSync(onDisk)).digest("hex")).toBe(w.sha256);
    }
  });

  it("addresses everything relative to the manifest, unless it is the dev CDN build", () => {
    const m = validateManifest(JSON.parse(readFileSync(file, "utf8")));
    expect(m.wheelsUrl.startsWith("/")).toBe(false);
    if (!m.indexURL.startsWith("https://")) expect(m.indexURL.startsWith("/")).toBe(false);
  });
});
