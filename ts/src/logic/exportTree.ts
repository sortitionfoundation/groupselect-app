/**
 * The component tree of the Export dialog, as pure functions (the Qt
 * `GSExportDialog` kept this in widget state).
 *
 * XLSX: checkable, cascading and tri-state. The state is the set of checked
 * *leaves* (raw / mapped / terminology, each round, and a setup that has no
 * rounds); every inner node's state is derived from its leaves.
 * CSV: exactly one node is selected ("All" never can be).
 */
import type { ExportSelection, ExportTree, NamedSetup, SetupScope } from "../api/types";

export type NodeKind = "raw" | "mapped" | "terms" | "all" | "setup" | "allocation";

export interface TreeNode {
  /** Unique: "raw", "mapped", "terms", "all", "s<id>", "a<id>". */
  id: string;
  kind: NodeKind;
  label: string;
  /** `setup_id` / `allocation_id` of the node. */
  refId?: number;
  /** Owning setup, for allocations. */
  setupId?: number;
  disabled: boolean;
  children: TreeNode[];
}

export type CheckState = "checked" | "partial" | "unchecked";

export const setupNodeId = (id: number): string => `s${id}`;
export const allocationNodeId = (id: number): string => `a${id}`;

export function buildTree(t: Pick<ExportTree, "hasData" | "setups">): TreeNode[] {
  const data = (id: NodeKind, label: string): TreeNode => ({
    id,
    kind: id,
    label,
    disabled: !t.hasData,
    children: [],
  });
  return [
    data("raw", "Raw participant data"),
    data("mapped", "Mapped participant data"),
    data("terms", "Terminology"),
    {
      id: "all",
      kind: "all",
      label: "All",
      // Without setups there is nothing under it (and it cannot be a CSV).
      disabled: t.setups.length === 0,
      children: t.setups.map(
        (s: NamedSetup): TreeNode => ({
          id: setupNodeId(s.setup_id),
          kind: "setup",
          label: s.name,
          refId: s.setup_id,
          disabled: false,
          children: s.allocations.map((a) => ({
            id: allocationNodeId(a.allocation_id),
            kind: "allocation",
            label: a.name,
            refId: a.allocation_id,
            setupId: s.setup_id,
            disabled: false,
            children: [],
          })),
        }),
      ),
    },
  ];
}

export function flatten(nodes: TreeNode[]): TreeNode[] {
  return nodes.flatMap((n) => [n, ...flatten(n.children)]);
}

export function findNode(nodes: TreeNode[], id: string): TreeNode | undefined {
  return flatten(nodes).find((n) => n.id === id);
}

/** The leaves under (and including) `node` that can be checked. */
export function leaves(node: TreeNode): TreeNode[] {
  if (node.children.length === 0) return node.disabled ? [] : [node];
  return node.children.flatMap(leaves);
}

export function checkState(node: TreeNode, checked: ReadonlySet<string>): CheckState {
  const ls = leaves(node);
  if (ls.length === 0) return "unchecked";
  const n = ls.filter((l) => checked.has(l.id)).length;
  return n === 0 ? "unchecked" : n === ls.length ? "checked" : "partial";
}

/** Click on a checkbox: partial and unchecked become checked, checked clears. */
export function toggle(node: TreeNode, checked: ReadonlySet<string>): Set<string> {
  const next = new Set(checked);
  const ls = leaves(node);
  if (checkState(node, checked) === "checked") for (const l of ls) next.delete(l.id);
  else for (const l of ls) next.add(l.id);
  return next;
}

// -- XLSX ------------------------------------------------------------------

export function selectionFromChecked(tree: TreeNode[], checked: ReadonlySet<string>): ExportSelection {
  const node = (id: string): TreeNode => findNode(tree, id)!;
  const all = node("all");
  const selection: ExportSelection = {
    raw_data: checkState(node("raw"), checked) === "checked",
    mapped_data: checkState(node("mapped"), checked) === "checked",
    terminology: checkState(node("terms"), checked) === "checked",
    all_results: checkState(all, checked) === "checked",
    setups: {},
  };
  if (!selection.all_results) {
    for (const setup of all.children) {
      const state = checkState(setup, checked);
      if (state === "checked") selection.setups[String(setup.refId)] = "all";
      else if (state === "partial") {
        const ids = setup.children.filter((a) => checked.has(a.id)).map((a) => a.refId!);
        if (ids.length) selection.setups[String(setup.refId)] = ids;
      }
    }
  }
  return selection;
}

export function checkedFromSelection(tree: TreeNode[], sel: ExportSelection): Set<string> {
  const checked = new Set<string>();
  const addAll = (n: TreeNode): void => leaves(n).forEach((l) => checked.add(l.id));
  const byId = (id: string): TreeNode => findNode(tree, id)!;
  if (sel.raw_data) addAll(byId("raw"));
  if (sel.mapped_data) addAll(byId("mapped"));
  if (sel.terminology) addAll(byId("terms"));
  if (sel.all_results) addAll(byId("all"));
  else {
    for (const setup of byId("all").children) {
      const scope: SetupScope | undefined = sel.setups[String(setup.refId)];
      if (scope === "all" || scope === "summary_only") addAll(setup);
      else if (Array.isArray(scope)) {
        for (const a of setup.children) if (scope.includes(a.refId!)) checked.add(a.id);
      }
    }
  }
  return checked;
}

// -- CSV -------------------------------------------------------------------

export function selectionFromCsvNode(node: TreeNode | undefined): ExportSelection {
  const sel: ExportSelection = {
    raw_data: false,
    mapped_data: false,
    terminology: false,
    all_results: false,
    setups: {},
  };
  if (!node) return sel;
  if (node.kind === "raw") sel.raw_data = true;
  else if (node.kind === "mapped") sel.mapped_data = true;
  else if (node.kind === "terms") sel.terminology = true;
  else if (node.kind === "setup") sel.setups[String(node.refId)] = "summary_only";
  else if (node.kind === "allocation") sel.setups[String(node.setupId)] = [node.refId!];
  return sel;
}

export function csvNodeFromSelection(tree: TreeNode[], sel: ExportSelection): string | null {
  if (sel.raw_data) return "raw";
  if (sel.mapped_data) return "mapped";
  if (sel.terminology) return "terms";
  const setups = findNode(tree, "all")!.children;
  for (const [key, scope] of Object.entries(sel.setups)) {
    const setup = setups.find((s) => String(s.refId) === key);
    if (!setup) continue;
    if (scope === "summary_only") return setup.id;
    if (Array.isArray(scope)) {
      const a = setup.children.find((c) => scope.includes(c.refId!));
      if (a) return a.id;
    }
  }
  return null;
}

export function isEmptySelection(sel: ExportSelection): boolean {
  return !(
    sel.raw_data ||
    sel.mapped_data ||
    sel.terminology ||
    sel.all_results ||
    Object.keys(sel.setups).length
  );
}
