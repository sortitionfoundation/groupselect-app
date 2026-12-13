/** Conversions between the DnD components' moves and the engine's params. */
import type { DropMove } from "@sf/base-app";
import type { FieldModeName, FieldsUsage, ResultsGrid } from "../api/types";

/**
 * `DropMove.toIndex` is the index *after* the item left its source list;
 * `fields.move` wants the insertion point in the target list *as shown*
 * (the engine subtracts the removal itself for a same-list move).
 */
export function engineInsertIndex(move: DropMove, fromIndex: number): number {
  if (move.fromList === move.toList && move.toIndex >= fromIndex) return move.toIndex + 1;
  return move.toIndex;
}

/** Optimistic version of `fields.move` (the engine's result replaces it). */
export function applyFieldMove(
  usage: FieldsUsage,
  fieldId: number,
  to: FieldModeName,
  toIndexAfterRemoval: number,
): FieldsUsage {
  const field = usage.modes.flatMap((m) => m.fields).find((f) => f.field_id === fieldId);
  if (!field) return usage;
  return {
    ...usage,
    modes: usage.modes.map((m) => {
      const without = m.fields.filter((f) => f.field_id !== fieldId);
      if (m.mode !== to) return { ...m, fields: without };
      const at = Math.max(0, Math.min(toIndexAfterRemoval, without.length));
      return { ...m, fields: [...without.slice(0, at), field, ...without.slice(at)] };
    }),
  };
}

export interface GridMove {
  fromGroup: number;
  fromRow: number;
  toGroup: number;
  /** Insertion point in the target group as shown before the move. */
  toRow: number;
}

/** The participants of group `g` (the grid pads short groups with `null`). */
export function groupMembers(grid: Pick<ResultsGrid, "cells" | "groups">, g: number): string[] {
  const size = grid.groups[g]?.size ?? 0;
  return (grid.cells[g] ?? []).slice(0, size).filter((c): c is string => c !== null);
}

/**
 * Optimistic version of `results.moveParticipant`: only the cells move; the
 * stats blocks are left for the authoritative view (the UI dims them).
 */
export function applyGridMove(grid: ResultsGrid, m: GridMove): ResultsGrid {
  const members = grid.groups.map((_, g) => groupMembers(grid, g));
  const from = members[m.fromGroup];
  const to = members[m.toGroup];
  if (!from || !to || m.fromRow < 0 || m.fromRow >= from.length) return grid;
  const [label] = from.splice(m.fromRow, 1) as [string];
  let at = m.toRow;
  if (m.toGroup === m.fromGroup && m.fromRow < m.toRow) at -= 1;
  to.splice(Math.max(0, Math.min(at, to.length)), 0, label);
  const rows = Math.max(0, ...members.map((g) => g.length));
  return {
    ...grid,
    rows,
    groups: grid.groups.map((g, i) => ({ ...g, size: members[i]!.length })),
    cells: members.map((g) => [...g, ...Array<null>(rows - g.length).fill(null)]),
    dropTargets: members.map((g, i) => ({ group: i, maxRow: g.length })),
  };
}
