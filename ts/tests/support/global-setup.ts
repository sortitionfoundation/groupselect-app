// Runs in vitest's main process: its reporter needs `Map.groupBy` (Node 21+).
import "./groupby-polyfill.mjs";

export default function setup(): void {}
