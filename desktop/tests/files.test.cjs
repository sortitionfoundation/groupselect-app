"use strict";
const assert = require("node:assert/strict");
const fs = require("node:fs");
const os = require("node:os");
const path = require("node:path");
const { test } = require("node:test");
const { FileMemory, createFileApi } = require("../src/files.cjs");

function setup(dialog = {}) {
  const dir = fs.mkdtempSync(path.join(os.tmpdir(), "gs-files-"));
  const memFile = path.join(dir, "state", "files.json");
  const memory = new FileMemory(memFile);
  const calls = [];
  const api = createFileApi({
    memory,
    defaultDir: () => dir,
    dialog: {
      showOpenDialog: async (_w, o) => (calls.push(["open", o]), dialog.open ?? { canceled: true, filePaths: [] }),
      showSaveDialog: async (_w, o) => (calls.push(["save", o]), dialog.save ?? { canceled: true }),
    },
  });
  return { dir, memFile, memory, api, calls };
}

test("save asks for a path, writes the bytes and remembers the file and its folder", async () => {
  const target = path.join(setup().dir, "p.gspr"); // a private directory, not the shared temp folder
  const s = setup({ save: { canceled: false, filePath: target } });
  const r = await s.api.saveFile(null, {
    name: "p.gspr",
    bytes: new Uint8Array([1, 2, 3]),
    filters: [{ description: "Project", extensions: [".gspr"] }],
    id: "project",
  });
  assert.deepEqual(r, { name: path.basename(target), path: target });
  assert.deepEqual([...fs.readFileSync(target)], [1, 2, 3]);
  assert.deepEqual(s.calls[0][1].filters, [{ name: "Project", extensions: ["gspr"] }]);
  assert.ok(s.memory.isKnown(target));
  assert.equal(s.memory.dirs.project, path.dirname(target));
});

test("a second save to a known path overwrites it without asking again", async () => {
  const target = path.join(setup().dir, "p.gspr");
  const s = setup({ save: { canceled: false, filePath: target } });
  await s.api.saveFile(null, { name: "x", bytes: new Uint8Array([1]) });
  const r = await s.api.saveFile(null, { name: "x", bytes: new Uint8Array([9, 9]), path: target });
  assert.equal(r.path, target);
  assert.equal(s.calls.length, 1); // only the first save showed a dialog
  assert.deepEqual([...fs.readFileSync(target)], [9, 9]);
  // The atomic write leaves no temporary sibling behind (checked in a directory only we use).
  assert.deepEqual(fs.readdirSync(path.dirname(target)), ["p.gspr"]);
});

test("a cancelled dialog returns null and writes nothing", async () => {
  const s = setup();
  assert.equal(await s.api.saveFile(null, { name: "x", bytes: new Uint8Array([1]) }), null);
  assert.equal(await s.api.openFile(null, { filters: [] }), null);
});

test("a path the user never chose is refused, for reading and for writing", async () => {
  const s = setup();
  const secret = path.join(s.dir, "secret.txt");
  fs.writeFileSync(secret, "top secret");
  assert.equal(await s.api.openFile(null, { path: secret }), null);
  const r = await s.api.saveFile(null, { name: "x", bytes: new Uint8Array([1]), path: secret });
  assert.equal(r, null); // fell back to the dialog, which was cancelled
  assert.equal(fs.readFileSync(secret, "utf8"), "top secret");
});

test("open returns the bytes of a picked file, and recents can reopen it", async () => {
  const s = setup();
  const file = path.join(s.dir, "data.csv");
  fs.writeFileSync(file, "a,b\n1,2\n");
  const s2 = setup({ open: { canceled: false, filePaths: [file] } });
  const opened = await s2.api.openFile(null, { filters: [], id: "import" });
  assert.equal(opened.name, "data.csv");
  assert.equal(Buffer.from(opened.bytes).toString(), "a,b\n1,2\n");
  assert.equal(opened.path, file);
  const again = await s2.api.openFile(null, { filters: [], path: file });
  assert.equal(again.name, "data.csv");
});

test("a known file that has since been deleted reads as null, not an error", async () => {
  const s = setup();
  const file = path.join(s.dir, "gone.csv");
  s.memory.remember("import", file);
  assert.equal(await s.api.openFile(null, { path: file }), null);
});

test("the known set survives a restart", () => {
  const s = setup();
  s.memory.remember("project", path.join(s.dir, "a.gspr"));
  const again = new FileMemory(s.memFile);
  assert.ok(again.isKnown(path.join(s.dir, "a.gspr")));
  assert.equal(again.dirs.project, s.dir);
});
