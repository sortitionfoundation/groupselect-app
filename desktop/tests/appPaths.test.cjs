"use strict";
const assert = require("node:assert/strict");
const path = require("node:path");
const { test } = require("node:test");
const { CSP, mimeFor, resolveAppPath, toElectronFilters } = require("../src/appPaths.cjs");

const root = path.resolve("/srv/site");

test("resolves files and directory indexes inside the root", () => {
  assert.equal(resolveAppPath(root, "/"), path.join(root, "index.html"));
  assert.equal(resolveAppPath(root, "/assets/a.js"), path.join(root, "assets", "a.js"));
  assert.equal(resolveAppPath(root, "/wheels/"), path.join(root, "wheels", "index.html"));
  assert.equal(resolveAppPath(root, "/pyodide-1/pyodide.asm.wasm"), path.join(root, "pyodide-1", "pyodide.asm.wasm"));
});

test("refuses anything that escapes the root", () => {
  for (const p of ["/../secret", "/a/../../secret", "/%2e%2e/secret", "/%2e%2e%2fsecret", "/a%00b", "/..%5csecret", "/%E0%A4%A"]) {
    assert.equal(resolveAppPath(root, p), null, p);
  }
});

test("a sibling directory sharing the root's prefix is outside it", () => {
  assert.equal(resolveAppPath(root, "/../site-other/x"), null);
});

test("wasm is served as application/wasm, unknown types as octet-stream", () => {
  assert.equal(mimeFor("pyodide.asm.wasm"), "application/wasm");
  assert.equal(mimeFor("entry.JS"), "text/javascript; charset=utf-8");
  assert.equal(mimeFor("x.unknown"), "application/octet-stream");
});

test("converts base-app file filters to Electron's", () => {
  assert.deepEqual(toElectronFilters([{ description: "GroupSelect project", extensions: [".gspr"] }]), [
    { name: "GroupSelect project", extensions: ["gspr"] },
  ]);
  assert.equal(toElectronFilters([]), undefined);
  assert.equal(toElectronFilters(undefined), undefined);
});

test("the CSP allows no remote origins and no eval", () => {
  assert.ok(!/https?:/.test(CSP));
  assert.ok(!CSP.includes("'unsafe-eval'"));
  assert.ok(CSP.includes("'wasm-unsafe-eval'"));
});
