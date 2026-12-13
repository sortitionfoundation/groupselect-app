// Vitest 5's reporter calls `Map.groupBy` (Node 21+) when printing failures.
if (typeof Map.groupBy !== "function") {
  Map.groupBy = (items, fn) => {
    const m = new Map();
    let i = 0;
    for (const x of items) {
      const k = fn(x, i++);
      if (!m.has(k)) m.set(k, []);
      m.get(k).push(x);
    }
    return m;
  };
}
if (typeof Object.groupBy !== "function") {
  Object.groupBy = (items, fn) => {
    const o = Object.create(null);
    let i = 0;
    for (const x of items) (o[fn(x, i)] ??= []).push(x), i++;
    return o;
  };
}
