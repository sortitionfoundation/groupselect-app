<script lang="ts">
  import { untrack } from "svelte";
  import { Button, Modal } from "@sf/base-app";
  import type { ExportFormat, ExportSelection, ExportTree } from "../api/types";
  import {
    buildTree,
    checkState,
    checkedFromSelection,
    csvNodeFromSelection,
    findNode,
    flatten,
    isEmptySelection,
    selectionFromCsvNode,
    selectionFromChecked,
    toggle,
    type TreeNode,
  } from "../logic/exportTree";
  import { getApp } from "../state/context";

  interface Props {
    tree: ExportTree;
  }
  let { tree }: Props = $props();

  const app = getApp();
  // The dialog edits a copy: what the engine knows at the moment it opens.
  const info = untrack(() => tree);
  const nodes = buildTree(info);

  let format = $state<ExportFormat>(info.settings?.format ?? "xlsx");
  let sep = $state(info.settings?.csv_sep ?? ";");
  let quote = $state(info.settings?.csv_quote ?? '"');
  let checked = $state<Set<string>>(new Set());
  let current = $state<string | null>(null);
  let busy = $state(false);

  function applySelection(f: ExportFormat, sel: ExportSelection) {
    if (f === "csv") current = csvNodeFromSelection(nodes, sel);
    else checked = checkedFromSelection(nodes, sel);
  }
  // Start from the last export, or the defaults.
  applySelection(
    untrack(() => format),
    info.settings?.selection ?? info.defaults[info.settings?.format ?? "xlsx"],
  );

  function setFormat(f: ExportFormat) {
    if (f === format) return;
    format = f;
    applySelection(f, info.defaults[f]);
  }

  const selection = $derived(
    format === "csv"
      ? selectionFromCsvNode(current ? findNode(nodes, current) : undefined)
      : selectionFromChecked(nodes, checked),
  );
  const empty = $derived(isEmptySelection(selection));

  async function ok() {
    if (empty || busy) return;
    busy = true;
    try {
      await app.runExport(format, selection, sep, quote);
    } finally {
      busy = false;
    }
  }

  const depth = (n: TreeNode): number => (n.kind === "setup" ? 1 : n.kind === "allocation" ? 2 : 0);
  const rows = flatten(nodes);
  /** An indeterminate checkbox needs the DOM property. */
  function indeterminate(el: HTMLInputElement, partial: boolean) {
    el.indeterminate = partial;
    return { update: (p: boolean) => (el.indeterminate = p) };
  }
</script>

<Modal title="Export as…" width="28rem" onclose={() => app.closeModal()}>
  <fieldset class="format">
    <legend>Format</legend>
    <label title="One workbook; every chosen component becomes a sheet.">
      <input type="radio" name="format" checked={format === "xlsx"} onchange={() => setFormat("xlsx")} />
      Excel workbook (.xlsx)
    </label>
    <label title="A single table only: pick exactly one component below.">
      <input type="radio" name="format" checked={format === "csv"} onchange={() => setFormat("csv")} />
      CSV file (.csv)
    </label>
  </fieldset>

  <fieldset class="csv" disabled={format !== "csv"}>
    <legend>CSV options</legend>
    <label title="Character to separate columns with.">
      <span>Separator</span>
      <select bind:value={sep}>
        {#each info.sepOptions as o (o.value)}<option value={o.value}>{o.label}</option>{/each}
      </select>
    </label>
    <label title="Character used to quote values containing the separator or other special characters.">
      <span>Quote character</span>
      <select bind:value={quote}>
        {#each info.quoteOptions as o (o.value)}<option value={o.value}>{o.label}</option>{/each}
      </select>
    </label>
  </fieldset>

  <p class="head">Components to export:</p>
  <ul
    class="tree"
    role="tree"
    aria-label="Components to export"
    title="Choose which participant data and results to export. In Excel mode, checking a setup exports its summary and every one of its rounds as separate sheets."
  >
    {#each rows as n (n.id)}
      {@const state = checkState(n, checked)}
      {@const selectable = format === "csv" ? n.kind !== "all" && !n.disabled : !n.disabled}
      <li role="treeitem" aria-selected={format === "csv" ? current === n.id : state === "checked"} style:padding-left="{depth(n) * 18}px">
        {#if format === "xlsx"}
          <label class:off={n.disabled}>
            <input
              type="checkbox"
              checked={state === "checked"}
              disabled={n.disabled}
              use:indeterminate={state === "partial"}
              onchange={() => (checked = toggle(n, checked))}
            />
            {n.label}
          </label>
        {:else}
          <button class:active={current === n.id} disabled={!selectable} onclick={() => (current = n.id)}>{n.label}</button>
        {/if}
      </li>
    {/each}
  </ul>
  {#snippet footer()}
    <Button onclick={() => app.closeModal()}>Cancel</Button>
    <Button variant="primary" disabled={empty || busy} onclick={ok}>OK</Button>
  {/snippet}
</Modal>

<style>
  fieldset {
    margin: 0 0 10px;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    display: grid;
    gap: 6px;
  }
  fieldset:disabled {
    opacity: 0.55;
  }
  legend {
    padding: 0 4px;
    font-size: 0.85rem;
  }
  .csv label {
    display: grid;
    grid-template-columns: 8rem 1fr;
    align-items: center;
  }
  select {
    font: inherit;
    padding: 3px 6px;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    background: var(--sf-bg);
    color: var(--sf-fg);
  }
  .head {
    margin: 0 0 4px;
  }
  .tree {
    margin: 0;
    padding: 4px;
    list-style: none;
    max-height: 16rem;
    overflow: auto;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
  }
  li label,
  li button {
    display: flex;
    align-items: center;
    gap: 6px;
    width: 100%;
    padding: 2px 6px;
    font: inherit;
    text-align: left;
    border: 0;
    border-radius: 4px;
    background: none;
    color: inherit;
  }
  li button {
    cursor: pointer;
  }
  li button:hover:not(:disabled) {
    background: var(--sf-bg-hover);
  }
  li button.active {
    background: var(--sf-accent);
    color: var(--sf-accent-fg);
  }
  li button:disabled,
  li label.off {
    opacity: 0.5;
    cursor: default;
  }
</style>
