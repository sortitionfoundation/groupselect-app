/**
 * A `Transport` backed by the *real* Python engine in a CPython child process
 * (`bridge.py`): everything above the worker boundary runs for real in tests,
 * without Pyodide or a browser.
 */
import { spawn, type ChildProcessWithoutNullStreams } from "node:child_process";
import { createInterface } from "node:readline";
import { fileURLToPath } from "node:url";
import { dirname, resolve } from "node:path";
import { createRpcClient, type RpcClient, type Transport } from "@sf/base-app";
import type { Api } from "../../src/api/methods";

const here = dirname(fileURLToPath(import.meta.url));
export const PYTHON = resolve(here, "../../../python/.venv/bin/python");
const SCRIPT = resolve(here, "bridge.py");

function encode(value: unknown): unknown {
  // `ArrayBuffer.isView`, not `instanceof`: jsdom and Node have different `Uint8Array`s.
  if (ArrayBuffer.isView(value)) {
    return { $b64: Buffer.from(value.buffer, value.byteOffset, value.byteLength).toString("base64") };
  }
  if (Array.isArray(value)) return value.map(encode);
  if (value && typeof value === "object") {
    return Object.fromEntries(Object.entries(value).map(([k, v]) => [k, encode(v)]));
  }
  return value;
}

function decode(value: unknown): unknown {
  if (Array.isArray(value)) return value.map(decode);
  if (value && typeof value === "object") {
    const o = value as Record<string, unknown>;
    if (Object.keys(o).length === 1 && typeof o.$b64 === "string") {
      return new Uint8Array(Buffer.from(o.$b64, "base64"));
    }
    return Object.fromEntries(Object.entries(o).map(([k, v]) => [k, decode(v)]));
  }
  return value;
}

export class PythonTransport implements Transport {
  private child: ChildProcessWithoutNullStreams;
  private handler: (m: unknown) => void = () => {};
  private errHandler: (m: string) => void = () => {};
  private dead = false;
  /** Every request, in order (tests assert on traffic). */
  readonly sent: Array<{ method: string; params: unknown }> = [];

  constructor() {
    this.child = spawn(PYTHON, [SCRIPT], { stdio: ["pipe", "pipe", "pipe"] });
    createInterface({ input: this.child.stdout }).on("line", (line) => {
      if (this.dead || !line.trim()) return;
      // Deliver asynchronously, as a real worker's postMessage does.
      const msg = decode(JSON.parse(line));
      queueMicrotask(() => !this.dead && this.handler(msg));
    });
    let stderr = "";
    this.child.stderr.on("data", (d) => (stderr += String(d)));
    this.child.on("exit", (code) => {
      if (!this.dead && code !== 0) this.errHandler(`engine exited with ${code}\n${stderr}`);
    });
  }

  post(message: unknown): void {
    if (this.dead) throw new Error("posted to a terminated engine");
    const m = message as { method: string; params: unknown };
    this.sent.push({ method: m.method, params: m.params });
    this.child.stdin.write(JSON.stringify(encode(message)) + "\n");
  }
  onMessage(h: (m: unknown) => void): void {
    this.handler = h;
  }
  onError(h: (m: string) => void): void {
    this.errHandler = h;
  }
  terminate(): void {
    this.dead = true;
    this.child.kill("SIGKILL");
  }
}

export interface Bridge {
  client: RpcClient<Api>;
  /** Every transport created (a restart creates another). */
  transports: PythonTransport[];
  dispose(): void;
}

export function createBridge(): Bridge {
  const transports: PythonTransport[] = [];
  const client = createRpcClient<Api>({
    createTransport: () => {
      const t = new PythonTransport();
      transports.push(t);
      return t;
    },
  });
  return {
    client,
    transports,
    dispose() {
      client.dispose();
      for (const t of transports) t.terminate();
    },
  };
}
