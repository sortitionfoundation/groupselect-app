import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";

const read = (rel: string) => readFileSync(resolve(__dirname, "../..", rel), "utf8");
const json = (rel: string) => JSON.parse(read(rel)).version as string;

// One version for the web app, the desktop app (the Microsoft Store needs it to increase with
// every submission), the engine wheel and the project-file envelope.
describe("version", () => {
  it("is the same everywhere", () => {
    const web = json("ts/package.json");
    expect(web).toMatch(/^\d+\.\d+\.\d+$/);
    expect(json("desktop/package.json")).toBe(web);
    expect(read("python/pyproject.toml")).toMatch(new RegExp(`^version = "${web}"$`, "m"));
    expect(read("python/groupselect_engine/__init__.py")).toContain(`__version__ = "${web}"`);
  });
});
