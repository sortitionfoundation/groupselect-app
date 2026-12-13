<script lang="ts">
  import { onMount, untrack } from "svelte";
  import { Button, Modal, PagedSource, VirtualGrid, type Block } from "@sf/base-app";
  import type { FileConfig, ImportPreview, UploadResult } from "../api/types";
  import { getApp } from "../state/context";
  import { defaultNames, previewConfig, commitColumns, clampRows } from "./importLogic";

  interface Props {
    upload: UploadResult;
  }
  let { upload }: Props = $props();

  const app = getApp();
  const token = untrack(() => upload.file_token);

  let meta = $state.raw<ImportPreview | null>(null);
  let loadError = $state<string | null>(null);
  let first = $state(1);
  let last = $state(1);
  let sheet = $state<string | number>(0);
  let sep = $state(";");
  let quote = $state('"');
  let names = $state<Record<number, string>>({});
  let enabled = $state<Record<number, boolean>>({});
  let busy = $state(false);

  const fileConfig = (): FileConfig => previewConfig(meta?.config, { sheet, sep, quote });

  const source = new PagedSource(async (row0, rows, col0, cols): Promise<Block> => {
    const params: Record<string, unknown> = { file_token: token, config: fileConfig(), row0, rows, col0 };
    if (cols !== undefined) params.cols = cols;
    const p = await app.fetchView<ImportPreview>("import.preview", params);
    return { dataToken: p.dataToken, row0: p.row0, rowLabels: p.rowLabels, cols: p.cols, cells: p.cells };
  });

  /** Fetch the sheet's shape (no cells) for the current sheet / separator / quote. */
  async function loadMeta(initial: boolean) {
    try {
      const m = await app.fetchView<ImportPreview>("import.preview", {
        file_token: token,
        config: initial ? {} : fileConfig(),
        row0: 0,
        rows: 0,
      });
      meta = m;
      if (initial) {
        sheet = m.config.sheet_name ?? 0;
        sep = m.config.sep ?? ";";
        quote = m.config.quotechar ?? '"';
      }
      first = m.suggested.first;
      last = m.suggested.last;
      const keep = initial ? {} : enabled;
      enabled = Object.fromEntries(m.columns.map((c) => [c.index, keep[c.index] ?? true]));
      if (initial) names = {};
      loadError = null;
    } catch (ex) {
      loadError = ex instanceof Error ? ex.message : String(ex);
    }
  }
  onMount(() => void loadMeta(true));

  $effect(() => {
    const m = meta;
    if (!m) return;
    source.setMeta({
      nRows: m.nRows,
      columns: m.columns.map((c) => ({
        id: c.index,
        title: enabled[c.index] === false ? `${c.excel} (skipped)` : names[c.index] ? `${c.excel}: ${names[c.index]}` : c.excel,
        width: 130,
      })),
      dataToken: m.dataToken,
    });
  });

  const nImported = $derived(Math.max(0, last - first + 1));
  const chosen = $derived(meta ? meta.columns.filter((c) => enabled[c.index] !== false) : []);
  const valid = $derived(meta !== null && first >= 1 && last >= first && last <= meta.nRows && chosen.length > 0);

  function setFirst(v: number) {
    if (!meta) return;
    ({ first, last } = clampRows(v, last, meta.nRows, "first"));
  }
  function setLast(v: number) {
    if (!meta) return;
    ({ first, last } = clampRows(first, v, meta.nRows, "last"));
  }

  async function autoDetect() {
    if (!meta) return;
    const found = await app.guard(() =>
      app.client.call("importing.detectHeadings", {
        file_token: token,
        row: first - 1,
        columns: chosen.map((c) => c.index),
        config: fileConfig(),
      }),
    );
    if (!found) return;
    if (found.names.length === 0) {
      app.dialogs.toast("There are no headings in the row above the first data row.");
      return;
    }
    names = { ...names, ...defaultNames(found.names) };
  }

  async function ok() {
    if (!meta || !valid) return;
    busy = true;
    try {
      await app.commitImport(token, commitColumns(chosen, names), {
        ...fileConfig(),
        first,
        last,
      });
    } finally {
      busy = false;
    }
  }

  const cancel = () => void app.cancelImport(token);
</script>

<Modal title="Import {upload.fileName}" width="min(64rem, 100%)" onclose={cancel}>
  {#if loadError}
    <p class="error" role="alert">{loadError}</p>
  {:else if !meta}
    <p>Reading the file…</p>
  {:else}
    <div class="opts">
      <label title="First row of the file to import as data (rows before it, e.g. a heading row, are skipped).">
        <span>First data row</span>
        <input
          type="number"
          min="1"
          max={meta.nRows}
          value={first}
          onchange={(ev) => setFirst(ev.currentTarget.valueAsNumber)}
        />
      </label>
      <label title="Last row of the file to import as data (rows after it are ignored).">
        <span>Last data row</span>
        <input
          type="number"
          min="1"
          max={meta.nRows}
          value={last}
          onchange={(ev) => setLast(ev.currentTarget.valueAsNumber)}
        />
      </label>
      {#if meta.sheets}
        <label title="Sheet of the Excel workbook to import data from.">
          <span>Sheet</span>
          <select
            value={String(sheet)}
            onchange={(ev) => {
              sheet = Number(ev.currentTarget.value);
              void loadMeta(false);
            }}
          >
            {#each meta.sheets as name, i (i)}<option value={String(i)}>{name}</option>{/each}
          </select>
        </label>
      {:else}
        <label title="Character separating columns in the file.">
          <span>Separator</span>
          <select
            value={sep}
            onchange={(ev) => {
              sep = ev.currentTarget.value;
              void loadMeta(false);
            }}
          >
            {#each meta.sepOptions as o (o.value)}<option value={o.value}>{o.label}</option>{/each}
          </select>
        </label>
        <label title="Character used to quote values containing the separator or other special characters.">
          <span>Quote character</span>
          <select
            value={quote}
            onchange={(ev) => {
              quote = ev.currentTarget.value;
              void loadMeta(false);
            }}
          >
            {#each meta.quoteOptions as o (o.value)}<option value={o.value}>{o.label}</option>{/each}
          </select>
        </label>
      {/if}
    </div>

    <div class="body">
      <div class="grid">
        <VirtualGrid {source} label="File preview" />
      </div>
      <fieldset class="cols">
        <legend>Columns to import</legend>
        <ul>
          {#each meta.columns as c (c.index)}
            <li class:off={enabled[c.index] === false}>
              <label class="use" title="Import this column.">
                <input type="checkbox" bind:checked={enabled[c.index]} aria-label="Import column {c.excel}" />
                <span class="letter">{c.excel}</span>
              </label>
              <input
                class="name"
                type="text"
                placeholder={c.excel}
                aria-label="Name of column {c.excel}"
                disabled={enabled[c.index] === false}
                bind:value={names[c.index]}
              />
            </li>
          {/each}
        </ul>
      </fieldset>
    </div>
    <p class="summary" aria-live="polite">
      {#if valid}
        {nImported} participants (rows {first}–{last}), {chosen.length} of {meta.nColumns} columns.
      {:else if chosen.length === 0}
        Choose at least one column.
      {:else}
        Check the first and last row.
      {/if}
    </p>
  {/if}
  {#snippet footer()}
    <span title="Read column names from the row just above the chosen first data row.">
      <Button onclick={autoDetect} disabled={!meta || first < 2}>Auto-detect headings</Button>
    </span>
    <Button variant="primary" disabled={!valid || busy} onclick={ok}>OK</Button>
    <Button onclick={cancel}>Cancel</Button>
  {/snippet}
</Modal>

<style>
  .opts {
    display: flex;
    flex-wrap: wrap;
    gap: 8px 18px;
    margin-bottom: 10px;
  }
  .opts label {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  .opts input[type="number"] {
    width: 6rem;
  }
  input,
  select {
    font: inherit;
    padding: 3px 6px;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    background: var(--sf-bg);
    color: var(--sf-fg);
  }
  .body {
    display: grid;
    grid-template-columns: 1fr minmax(11rem, 14rem);
    gap: 10px;
    height: min(22rem, 50vh);
  }
  @media (max-width: 700px) {
    .body {
      grid-template-columns: 1fr;
      height: min(30rem, 60vh);
      grid-template-rows: 1fr 1fr;
    }
  }
  .grid {
    min-width: 0;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }
  .cols {
    min-height: 0;
    min-width: 0;
    margin: 0;
    padding: 4px 8px;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    overflow: auto;
  }
  legend {
    padding: 0 4px;
    font-size: 0.85rem;
  }
  ul {
    margin: 0;
    padding: 0;
    list-style: none;
    display: grid;
    gap: 3px;
  }
  li {
    display: flex;
    align-items: center;
    gap: 6px;
  }
  li.off .letter {
    text-decoration: line-through;
    opacity: 0.6;
  }
  .use {
    display: flex;
    align-items: center;
    gap: 4px;
    min-width: 3rem;
  }
  .name {
    flex: 1;
    min-width: 0;
  }
  .summary {
    margin: 8px 0 0;
    color: var(--sf-fg-muted);
    font-size: 0.9rem;
  }
  .error {
    color: var(--sf-danger);
  }
</style>
