"use strict";
/**
 * Pure helpers for the Electron main process (no `electron` import, so `node --test` covers them).
 */
const path = require("node:path");

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".wasm": "application/wasm", // required for streaming compilation
  ".whl": "application/octet-stream",
  ".zip": "application/zip",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".ico": "image/x-icon",
  ".txt": "text/plain; charset=utf-8",
};

function mimeFor(file) {
  return MIME[path.extname(file).toLowerCase()] ?? "application/octet-stream";
}

/**
 * Map the path of an `app://` URL onto a file inside `root`. Returns null for anything that
 * would escape it (`..`, encoded separators, NUL bytes) or that cannot be decoded.
 */
function resolveAppPath(root, pathname) {
  let rel;
  try {
    rel = decodeURIComponent(pathname);
  } catch {
    return null;
  }
  if (rel.includes("\0") || rel.includes("\\")) return null;
  rel = rel.replace(/^\/+/, "");
  if (rel === "" || rel.endsWith("/")) rel += "index.html";
  const base = path.resolve(root);
  const file = path.resolve(base, rel);
  return file.startsWith(base + path.sep) ? file : null;
}

/** base-app's `FileFilter[]` (`{description, extensions: [".gspr"]}`) -> Electron's dialog filters. */
function toElectronFilters(filters) {
  if (!Array.isArray(filters) || filters.length === 0) return undefined;
  return filters.map((f) => ({
    name: String(f.description ?? "Files"),
    extensions: (f.extensions ?? []).map((e) => String(e).replace(/^\./, "")),
  }));
}

/**
 * Content-Security-Policy for the app. Everything is local; the one relaxation is
 * `'wasm-unsafe-eval'`, which Pyodide needs to compile WebAssembly.
 */
const CSP = [
  "default-src 'self'",
  "script-src 'self' 'wasm-unsafe-eval'",
  "style-src 'self' 'unsafe-inline'",
  "img-src 'self' data: blob:",
  "font-src 'self' data:",
  "connect-src 'self'",
  "worker-src 'self' blob:",
  "object-src 'none'",
  "base-uri 'none'",
  "form-action 'none'",
].join("; ");

module.exports = { CSP, mimeFor, resolveAppPath, toElectronFilters };
