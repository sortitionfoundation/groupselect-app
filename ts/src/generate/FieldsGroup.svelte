<script lang="ts">
  import { derived, get } from "svelte/store";
  import { DragCoordinator, DragList, createOverlay, type DragItem, type DropMove } from "@sf/base-app";
  import type { FieldModeName, FieldsUsage } from "../api/types";
  import { applyFieldMove, engineInsertIndex } from "../logic/moves";
  import { getApp } from "../state/context";
  import { useStore } from "../state/useView.svelte";
  import ContextMenu, { type ContextItem } from "../ui/ContextMenu.svelte";

  const app = getApp();
  const base = derived(app.views.view<FieldsUsage>("fields.usage"), (s) => s.view);
  const overlay = createOverlay<FieldsUsage>(base);
  const usage = useStore(overlay.view, null);
  const coordinator = new DragCoordinator();

  const items = (mode: FieldsUsage["modes"][number]): DragItem[] =>
    mode.fields.map((f) => ({ id: String(f.field_id), label: f.name }));

  function onmove(move: DropMove) {
    const current = get(overlay.view);
    if (!current) return;
    const fieldId = Number(move.itemId);
    const from = current.modes.find((m) => m.mode === move.fromList);
    const fromIndex = from?.fields.findIndex((f) => f.field_id === fieldId) ?? -1;
    if (fromIndex < 0) return;
    const to = move.toList as FieldModeName;
    const index = engineInsertIndex(move, fromIndex);
    void app.guard(() =>
      overlay.run(
        (v) => applyFieldMove(v, fieldId, to, move.toIndex),
        () => app.mutate("fields.move", { field_id: fieldId, mode: to, index }),
      ),
    );
  }

  /** Keyboard / context-menu path for moving a field to another list. */
  let menu = $state<{ x: number; y: number; items: ContextItem[] } | null>(null);

  function openMenu(ev: Event, x: number, y: number) {
    const li = (ev.target as HTMLElement).closest<HTMLElement>("li.item");
    const ul = li?.parentElement;
    const wrap = (ev.target as HTMLElement).closest<HTMLElement>("[data-mode]");
    if (!li || !ul || !wrap) return;
    const mode = wrap.dataset.mode as FieldModeName;
    const position = [...ul.querySelectorAll(":scope > li.item")].indexOf(li);
    const list = get(overlay.view)?.modes.find((m) => m.mode === mode);
    const field = list?.fields[position];
    if (!field || !list) return;
    ev.preventDefault();
    const others = get(overlay.view)!.modes.filter((m) => m.mode !== mode);
    menu = {
      x,
      y,
      items: others.map((m) => ({
        label: `Move to "${m.label.replace(/:$/, "")}"`,
        onselect: () =>
          onmove({ itemId: String(field.field_id), fromList: mode, toList: m.mode, toIndex: m.fields.length }),
      })),
    };
  }

  function onkeydown(ev: KeyboardEvent) {
    if (ev.key !== "Enter" && ev.key !== "ContextMenu" && !(ev.shiftKey && ev.key === "F10")) return;
    const r = (ev.target as HTMLElement).getBoundingClientRect();
    openMenu(ev, r.left + 8, r.bottom);
  }
</script>

<section class="group" aria-label="Field settings">
  <h3 title="Drag and drop participant-data columns between these lists to choose how each is used by the allocation algorithm.">
    Field settings
  </h3>
  {#if usage.value}
    <div class="lists">
      {#each usage.value.modes as mode (mode.mode)}
        <!-- svelte-ignore a11y_no_static_element_interactions -->
        <div
          class="col"
          data-mode={mode.mode}
          title={mode.tooltip}
          oncontextmenu={(ev) => openMenu(ev, ev.clientX, ev.clientY)}
          {onkeydown}
        >
          <DragList
            id={mode.mode}
            group="fields"
            title={mode.label}
            items={items(mode)}
            {coordinator}
            emptyText="Drop columns here"
            {onmove}
          />
        </div>
      {/each}
    </div>
    <p class="hint">Drag a column to another list, or select it and press Enter (or right-click) to move it.</p>
  {:else}
    <p class="hint">Open or import data to assign its columns.</p>
  {/if}
</section>

{#if menu}
  <ContextMenu x={menu.x} y={menu.y} items={menu.items} onclose={() => (menu = null)} />
{/if}

<style>
  .group {
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    padding: 8px 12px 10px;
  }
  h3 {
    margin: 0 0 6px;
    font-size: 0.95rem;
  }
  .lists {
    display: grid;
    grid-template-columns: repeat(5, minmax(8rem, 1fr));
    gap: 10px;
  }
  @media (max-width: 900px) {
    .lists {
      grid-template-columns: repeat(2, minmax(8rem, 1fr));
    }
  }
  .col {
    min-width: 0;
    display: flex;
    flex-direction: column;
  }
  .col :global(.list) {
    min-height: 7rem;
    max-height: 14rem;
  }
  .hint {
    margin: 8px 0 0;
    color: var(--sf-fg-muted);
    font-size: 0.85rem;
  }
</style>
