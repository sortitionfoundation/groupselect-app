import { describe, expect, it } from "vitest";
import type { DropMove } from "@sf/base-app";
import type { ExportSelection, FieldsUsage, ResultsGrid } from "../src/api/types";
import { applyFieldMove, applyGridMove, engineInsertIndex, groupMembers } from "../src/logic/moves";
import {
  allocationNodeId,
  buildTree,
  checkState,
  checkedFromSelection,
  csvNodeFromSelection,
  findNode,
  isEmptySelection,
  selectionFromChecked,
  selectionFromCsvNode,
  setupNodeId,
  toggle,
} from "../src/logic/exportTree";
import { clampRows, commitColumns, defaultNames, previewConfig } from "../src/importing/importLogic";
import { positionOfLabel } from "../src/state/tooltips.svelte";

const move = (fromList: string, toList: string, toIndex: number): DropMove => ({
  itemId: "x",
  fromList,
  toList,
  toIndex,
});

describe("engineInsertIndex", () => {
  it("passes a cross-list index through", () => {
    expect(engineInsertIndex(move("a", "b", 2), 5)).toBe(2);
  });
  it("turns a post-removal same-list index back into a 'before row' slot", () => {
    // [A B C D]: drag A below C -> final [B C A D]; slot "before D" is 3 as shown.
    expect(engineInsertIndex(move("a", "a", 2), 0)).toBe(3);
    // moving up is unchanged: drag D to the front.
    expect(engineInsertIndex(move("a", "a", 0), 3)).toBe(0);
  });
  it("matches the engine's own removal rule for every same-list move", () => {
    const items = ["A", "B", "C", "D", "E"];
    for (let from = 0; from < items.length; from++) {
      for (let to = 0; to < items.length; to++) {
        if (to === from) continue;
        const slot = engineInsertIndex(move("l", "l", to), from);
        // What `fields.move`/`results.moveParticipant` do with a slot:
        const rest = items.filter((_, i) => i !== from);
        const at = from < slot ? slot - 1 : slot;
        const out = [...rest.slice(0, at), items[from]!, ...rest.slice(at)];
        expect(out.indexOf(items[from]!)).toBe(to);
      }
    }
  });
});

const usage = (): FieldsUsage => ({
  key: "fields.usage",
  rev: 1,
  modes: (["Ignore", "Keep", "Label", "Diversify", "Cluster"] as const).map((mode) => ({
    mode,
    label: mode,
    tooltip: "",
    fields: mode === "Ignore" ? [0, 1, 2].map((i) => ({ field_id: i, name: `c${i}`, excel: "A" })) : [],
  })),
});

describe("applyFieldMove", () => {
  it("moves a field across lists at an index", () => {
    const v = applyFieldMove(usage(), 1, "Diversify", 0);
    expect(v.modes[0]!.fields.map((f) => f.field_id)).toEqual([0, 2]);
    expect(v.modes[3]!.fields.map((f) => f.field_id)).toEqual([1]);
  });
  it("reorders within a list using the post-removal index", () => {
    const v = applyFieldMove(usage(), 0, "Ignore", 2);
    expect(v.modes[0]!.fields.map((f) => f.field_id)).toEqual([1, 2, 0]);
  });
  it("ignores an unknown field", () => {
    const u = usage();
    expect(applyFieldMove(u, 99, "Keep", 0)).toBe(u);
  });
});

const grid = (): ResultsGrid => ({
  key: "results.grid",
  rev: 1,
  setup_id: 1,
  allocation_id: 1,
  groups: [
    { index: 0, title: "Group 1", size: 3, statsBlock: "s0" },
    { index: 1, title: "Group 2", size: 2, statsBlock: "s1" },
  ],
  rows: 3,
  cells: [
    ["a", "b", "c"],
    ["d", "e", null],
  ],
  overallBlock: "",
  diversityBlock: "",
  dropTargets: [
    { group: 0, maxRow: 3 },
    { group: 1, maxRow: 2 },
  ],
});

describe("applyGridMove", () => {
  it("moves between groups and pads the short one", () => {
    const g = applyGridMove(grid(), { fromGroup: 0, fromRow: 0, toGroup: 1, toRow: 1 });
    expect(groupMembers(g, 0)).toEqual(["b", "c"]);
    expect(groupMembers(g, 1)).toEqual(["d", "a", "e"]);
    expect(g.cells[0]).toEqual(["b", "c", null]);
    expect(g.groups.map((x) => x.size)).toEqual([2, 3]);
  });
  it("appends at the spare row", () => {
    const g = applyGridMove(grid(), { fromGroup: 1, fromRow: 0, toGroup: 0, toRow: 3 });
    expect(groupMembers(g, 0)).toEqual(["a", "b", "c", "d"]);
    expect(g.rows).toBe(4);
    expect(g.dropTargets[0]).toEqual({ group: 0, maxRow: 4 });
  });
  it("moves within a group, inserting before the row dropped on", () => {
    expect(groupMembers(applyGridMove(grid(), { fromGroup: 0, fromRow: 0, toGroup: 0, toRow: 2 }), 0)).toEqual([
      "b",
      "a",
      "c",
    ]);
    expect(groupMembers(applyGridMove(grid(), { fromGroup: 0, fromRow: 2, toGroup: 0, toRow: 0 }), 0)).toEqual([
      "c",
      "a",
      "b",
    ]);
  });
  it("leaves the stats blocks for the engine", () => {
    expect(applyGridMove(grid(), { fromGroup: 0, fromRow: 0, toGroup: 1, toRow: 0 }).groups[0]!.statsBlock).toBe("s0");
  });
  it("ignores a move from a row that is not there", () => {
    const g = grid();
    expect(applyGridMove(g, { fromGroup: 1, fromRow: 2, toGroup: 0, toRow: 0 })).toBe(g);
  });
});

describe("export tree", () => {
  const info = {
    hasData: true,
    setups: [
      {
        setup_id: 1,
        name: "S1",
        allocations: [
          { allocation_id: 10, name: "R1" },
          { allocation_id: 11, name: "R2" },
        ],
      },
      { setup_id: 2, name: "S2", allocations: [{ allocation_id: 20, name: "R1" }] },
    ],
  };
  const tree = buildTree(info);
  const empty = (): ExportSelection => ({
    raw_data: false,
    mapped_data: false,
    terminology: false,
    all_results: false,
    setups: {},
  });

  it("derives tri-state from the checked leaves", () => {
    const s1 = findNode(tree, setupNodeId(1))!;
    expect(checkState(s1, new Set())).toBe("unchecked");
    expect(checkState(s1, new Set([allocationNodeId(10)]))).toBe("partial");
    expect(checkState(s1, new Set([allocationNodeId(10), allocationNodeId(11)]))).toBe("checked");
  });

  it("cascades a click, and clears a fully checked node", () => {
    const all = findNode(tree, "all")!;
    const on = toggle(all, new Set());
    expect(checkState(all, on)).toBe("checked");
    expect(selectionFromChecked(tree, on).all_results).toBe(true);
    expect(checkState(all, toggle(all, on))).toBe("unchecked");
    // a partial parent becomes fully checked
    const partial = new Set([allocationNodeId(10)]);
    expect(checkState(findNode(tree, setupNodeId(1))!, toggle(findNode(tree, setupNodeId(1))!, partial))).toBe("checked");
  });

  it("reads a selection like the Qt dialog did", () => {
    const sel = selectionFromChecked(tree, new Set(["raw", allocationNodeId(10), allocationNodeId(20)]));
    expect(sel).toEqual({
      ...empty(),
      raw_data: true,
      setups: { "1": [10], "2": "all" },
    });
  });

  it("round-trips selections through the checked set", () => {
    const sel: ExportSelection = { ...empty(), mapped_data: true, terminology: true, setups: { "1": [10], "2": [20] } };
    expect(selectionFromChecked(tree, checkedFromSelection(tree, sel))).toEqual({
      ...sel,
      // a fully selected setup 2 reads back as "all"
      setups: { "1": [10], "2": "all" },
    });
    // every round of every setup is the same as "All"
    expect(
      selectionFromChecked(tree, checkedFromSelection(tree, { ...empty(), setups: { "1": "all", "2": [20] } })),
    ).toEqual({ ...empty(), all_results: true });
    const all: ExportSelection = { ...empty(), all_results: true };
    expect(selectionFromChecked(tree, checkedFromSelection(tree, all))).toEqual(all);
  });

  it("treats 'summary_only' as the whole setup in XLSX mode", () => {
    const c = checkedFromSelection(tree, { ...empty(), setups: { "1": "summary_only" } });
    expect(selectionFromChecked(tree, c).setups).toEqual({ "1": "all" });
  });

  it("disables data nodes without data and 'All' without setups", () => {
    const bare = buildTree({ hasData: false, setups: [] });
    expect(bare.every((n) => n.disabled)).toBe(true);
    expect(checkedFromSelection(bare, { ...empty(), raw_data: true }).size).toBe(0);
  });

  it("CSV: one node, 'All' never", () => {
    expect(selectionFromCsvNode(findNode(tree, setupNodeId(1)))).toEqual({ ...empty(), setups: { "1": "summary_only" } });
    expect(selectionFromCsvNode(findNode(tree, allocationNodeId(20)))).toEqual({ ...empty(), setups: { "2": [20] } });
    expect(isEmptySelection(selectionFromCsvNode(findNode(tree, "all")))).toBe(true);
    expect(isEmptySelection(selectionFromCsvNode(undefined))).toBe(true);
    expect(csvNodeFromSelection(tree, { ...empty(), setups: { "1": [11] } })).toBe(allocationNodeId(11));
    expect(csvNodeFromSelection(tree, { ...empty(), setups: { "9": "summary_only" } })).toBeNull();
    expect(csvNodeFromSelection(tree, { ...empty(), terminology: true })).toBe("terms");
  });
});

describe("import dialog logic", () => {
  it("keeps first <= last inside the sheet, moving the other bound", () => {
    expect(clampRows(5, 3, 10, "first")).toEqual({ first: 5, last: 5 });
    expect(clampRows(5, 3, 10, "last")).toEqual({ first: 3, last: 3 });
    expect(clampRows(0, 99, 10, "first")).toEqual({ first: 1, last: 10 });
    expect(clampRows(NaN, 4, 10, "first")).toEqual({ first: 1, last: 4 });
  });
  it("parses only what changes the parse", () => {
    expect(previewConfig({ first: 4, last: 9, decimal: "," }, { sheet: 1, sep: ",", quote: "'" })).toEqual({
      decimal: ",",
      sheet_name: 1,
      sep: ",",
      quotechar: "'",
    });
  });
  it("builds the commit columns", () => {
    expect(commitColumns([{ index: 0 }, { index: 2 }], { 0: " Name ", 2: "" })).toEqual([
      { index: 0, name: "Name" },
      { index: 2, name: null },
    ]);
    expect(defaultNames([{ index: 1, name: "Age" }, { index: 3, name: null }])).toEqual({ 1: "Age" });
  });
});

describe("positionOfLabel", () => {
  it("reads the 1-based participant number", () => {
    expect(positionOfLabel("Ann Lee (12)")).toBe(11);
    expect(positionOfLabel("7")).toBe(6);
    expect(positionOfLabel("Ann")).toBeNull();
  });
});
