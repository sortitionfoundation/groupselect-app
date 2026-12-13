#!/usr/bin/env node
/**
 * Serve `dist/` the way GitHub Pages will: under a path prefix, with correct MIME types
 * (notably `application/wasm`) and a short `Cache-Control`. Used by the e2e job so the
 * subpath and caching behaviour are exercised before anything is deployed.
 *
 *   node scripts/serve-dist.mjs [--dir dist] [--prefix /groupselect-app/] [--port 4173]
 */
import { createReadStream, existsSync, statSync } from "node:fs";
import { createServer } from "node:http";
import { extname, join, normalize, resolve, sep } from "node:path";

const args = process.argv.slice(2);
const opt = (name, fallback) => {
  const i = args.indexOf(`--${name}`);
  return i >= 0 ? args[i + 1] : fallback;
};
const dir = resolve(opt("dir", "dist"));
const prefix = opt("prefix", "/groupselect-app/");
const port = Number(opt("port", "4173"));

const TYPES = {
  ".html": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".wasm": "application/wasm",
  ".whl": "application/octet-stream",
  ".zip": "application/zip",
  ".svg": "image/svg+xml",
  ".png": "image/png",
};

createServer((req, res) => {
  const url = new URL(req.url ?? "/", "http://localhost");
  if (url.pathname === prefix.slice(0, -1)) {
    res.writeHead(301, { Location: prefix }).end();
    return;
  }
  if (!url.pathname.startsWith(prefix)) {
    res.writeHead(404).end("Not found (outside the base path)");
    return;
  }
  let file = normalize(join(dir, decodeURIComponent(url.pathname.slice(prefix.length))));
  if (file !== dir && !file.startsWith(dir + sep)) {
    res.writeHead(403).end();
    return;
  }
  if (existsSync(file) && statSync(file).isDirectory()) file = join(file, "index.html");
  if (!existsSync(file)) {
    res.writeHead(404).end("Not found");
    return;
  }
  res.writeHead(200, {
    "Content-Type": TYPES[extname(file)] ?? "application/octet-stream",
    "Content-Length": statSync(file).size,
    // What Pages sends: not configurable there, and short.
    "Cache-Control": "max-age=600",
  });
  createReadStream(file).pipe(res);
}).listen(port, () => console.log(`Serving ${dir} at http://localhost:${port}${prefix}`));
