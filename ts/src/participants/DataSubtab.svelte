<script lang="ts">
  import { PagedSource, VirtualGrid, type Block } from "@sf/base-app";
  import type { ParticipantsMeta, ParticipantsPage } from "../api/types";
  import { getApp } from "../state/context";
  import { useView } from "../state/useView.svelte";
  import { ParticipantTips } from "../state/tooltips.svelte";
  import ContextMenu, { type ContextItem } from "../ui/ContextMenu.svelte";
  import HoverTip from "../ui/HoverTip.svelte";

  const app = getApp();
  const meta = useView<ParticipantsMeta>(app.views, "participants.meta");

  /** Params without the keys a call left out (`undefined` is not "absent" for Python). */
  const defined = (o: Record<string, unknown>): Record<string, unknown> =>
    Object.fromEntries(Object.entries(o).filter(([, v]) => v !== undefined));

  const source = new PagedSource(async (row0, rows, col0, cols): Promise<Block> => {
    const page = await app.fetchView<ParticipantsPage>("participants.page", defined({ row0, rows, col0, cols }));
    return {
      dataToken: page.dataToken,
      row0: page.row0,
      rowLabels: page.rowLabels,
      cols: page.cols,
      cells: page.cells,
    };
  });

  $effect(() => {
    const m = meta.view;
    if (m?.hasData) {
      source.setMeta({
        nRows: m.nRows,
        columns: m.columns.map((c) => ({ id: c.field_id, title: c.name })),
        dataToken: m.dataToken ?? "",
      });
    } else {
      source.setMeta({ nRows: 0, columns: [], dataToken: "" });
    }
  });

  // -- column menu ----------------------------------------------------------
  let menu = $state<{ x: number; y: number; items: ContextItem[] } | null>(null);

  function columnMenu(col: number, ev: MouseEvent) {
    const column = meta.view?.columns[col];
    if (!column) return;
    menu = {
      x: ev.clientX,
      y: ev.clientY,
      items: [
        { label: "Rename column…", onselect: () => void rename(column.field_id, column.name) },
        { label: "Disable column", danger: true, onselect: () => void disable(column.field_id, column.name) },
      ],
    };
  }

  async function rename(fieldId: number, current: string) {
    const name = await app.prompt({
      title: "Rename column",
      label: "Column name (leave empty to use the spreadsheet letters):",
      initial: current,
      confirmLabel: "Rename",
      allowEmpty: true,
    });
    if (name === null) return;
    await app.guard(() => app.mutate("participants.renameColumn", { field_id: fieldId, name: name.trim() || null }));
  }

  async function disable(fieldId: number, name: string) {
    const answer = await app.dialogs.confirm({
      title: "Disable column",
      message: `Remove the column "${name}" from the project? It is only available again after importing the data once more.`,
      buttons: [
        { id: "disable", label: "Disable", variant: "danger" },
        { id: "cancel", label: "Cancel" },
      ],
      cancelId: "cancel",
    });
    if (answer !== "disable") return;
    await app.guard(() => app.mutate("participants.disableColumn", { field_id: fieldId }));
  }

  // -- hover tooltip (fetched lazily, cached by row) --------------------------
  const tips = new ParticipantTips(app);
  $effect(() => {
    void meta.view?.dataToken;
    tips.clear();
  });
</script>

<svelte:window onpointermove={(e) => tips.track(e)} />

<!-- svelte-ignore a11y_no_static_element_interactions -->
<div class="wrap" onpointerleave={() => tips.hide()} onwheel={() => tips.hide()} title="">
  {#if meta.view && !meta.view.hasData}
    <p class="empty">
      No participants' data yet. Choose <b>Data → Import file…</b>, or <b>Data → Load example</b> to try the app.
    </p>
  {:else}
    <p class="hint">
      Imported participants' data. Right-click a column header to rename or disable that column.
      {#if meta.view?.title}<span class="muted">Source: {meta.view.title}</span>{/if}
    </p>
    <VirtualGrid {source} label="Participants' data" oncolumncontextmenu={columnMenu} oncellhover={(row) => tips.show(row)} />
  {/if}
</div>

<HoverTip tip={tips.tip} />
{#if menu}
  <ContextMenu x={menu.x} y={menu.y} items={menu.items} onclose={() => (menu = null)} />
{/if}

<style>
  .wrap {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .hint,
  .empty {
    margin: 0;
    color: var(--sf-fg-muted);
  }
  .empty {
    margin: auto;
    text-align: center;
  }
  .muted {
    margin-left: 12px;
  }
</style>
