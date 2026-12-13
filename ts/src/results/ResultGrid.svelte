<script lang="ts">
  import { untrack } from "svelte";
  import { derived, get } from "svelte/store";
  import { DragCoordinator, DragList, createOverlay, type DragItem, type DropMove } from "@sf/base-app";
  import type { ResultsGrid } from "../api/types";
  import { applyGridMove, engineInsertIndex, groupMembers } from "../logic/moves";
  import { getApp } from "../state/context";
  import { ParticipantTips, positionOfLabel } from "../state/tooltips.svelte";
  import { useStore } from "../state/useView.svelte";
  import ContextMenu, { type ContextItem } from "../ui/ContextMenu.svelte";
  import HoverTip from "../ui/HoverTip.svelte";

  interface Props {
    setupId: number;
    allocationId: number;
  }
  let { setupId: sid, allocationId: aid }: Props = $props();
  // The parent re-creates this component per selection (`{#key}`).
  const setupId = untrack(() => sid);
  const allocationId = untrack(() => aid);

  const app = getApp();
  const base = derived(
    app.views.view<ResultsGrid>("results.grid", { setup_id: setupId, allocation_id: allocationId }),
    (s) => s.view,
  );
  const overlay = createOverlay<ResultsGrid>(base);
  const grid = useStore(overlay.view, null);
  const pending = useStore(overlay.active, false);
  const coordinator = new DragCoordinator();
  const tips = new ParticipantTips(app);

  const listId = (g: number): string => `g${g}`;
  const groupOf = (id: string): number => Number(id.slice(1));

  function items(g: ResultsGrid, index: number): DragItem[] {
    return groupMembers(g, index).map((label, row) => ({ id: `${index}:${row}`, label }));
  }

  function onmove(move: DropMove) {
    const current = get(overlay.view);
    if (!current) return;
    const [fromGroup, fromRow] = move.itemId.split(":").map(Number) as [number, number];
    const toGroup = groupOf(move.toList);
    const toRow = engineInsertIndex(move, fromRow);
    void app.guard(() =>
      overlay.run(
        (g) => applyGridMove(g, { fromGroup, fromRow, toGroup, toRow }),
        () =>
          app.mutate("results.moveParticipant", {
            setup_id: setupId,
            allocation_id: allocationId,
            from_group: fromGroup,
            from_row: fromRow,
            to_group: toGroup,
            to_row: toRow,
          }),
      ),
    );
  }

  /** Keyboard / context-menu path for moving a participant to another group (appends). */
  let menu = $state<{ x: number; y: number; items: ContextItem[] } | null>(null);

  function openMenu(ev: Event, x: number, y: number) {
    const li = (ev.target as HTMLElement).closest<HTMLElement>("li.item");
    const ul = li?.parentElement as HTMLElement | null | undefined;
    const current = get(overlay.view);
    if (!li || !ul || !current) return;
    const from = groupOf(ul.dataset.draglist ?? "");
    const row = [...ul.querySelectorAll(":scope > li.item")].indexOf(li);
    const label = groupMembers(current, from)[row];
    if (label === undefined) return;
    ev.preventDefault();
    tips.hide();
    menu = {
      x,
      y,
      items: current.groups
        .filter((g) => g.index !== from)
        .map((g) => ({
          label: `Move to ${g.title}`,
          onselect: () =>
            onmove({
              itemId: `${from}:${row}`,
              fromList: listId(from),
              toList: listId(g.index),
              toIndex: groupMembers(current, g.index).length,
            }),
        })),
    };
  }

  function onkeydown(ev: KeyboardEvent) {
    if (ev.key !== "Enter" && ev.key !== "ContextMenu" && !(ev.shiftKey && ev.key === "F10")) return;
    if (!(ev.target as HTMLElement).matches("li.item")) return;
    const r = (ev.target as HTMLElement).getBoundingClientRect();
    openMenu(ev, r.left + 8, r.bottom);
  }

  function hover(ev: PointerEvent, label: string) {
    tips.track(ev);
    const pos = positionOfLabel(label);
    if (pos !== null) tips.show(pos);
  }
</script>

<svelte:window onpointermove={(e) => tips.track(e)} />

{#if grid.value}
  {@const g = grid.value}
  <div
    class="scroll"
    onpointerleave={() => tips.hide()}
    onscroll={() => tips.hide()}
    oncontextmenu={(ev) => openMenu(ev, ev.clientX, ev.clientY)}
    {onkeydown}
    role="presentation"
  >
    <div class="cols" style:--n={g.groups.length}>
      <div class="overall" aria-label="Overall statistics">
        <h4>All groups</h4>
        <div class="block" class:dim={pending.value}>{g.overallBlock}{g.diversityBlock}</div>
      </div>
      {#each g.groups as grp (grp.index)}
        <div class="group" aria-label={grp.title}>
          <h4>{grp.title}</h4>
          <DragList
            id={listId(grp.index)}
            group="participants"
            items={items(g, grp.index)}
            {coordinator}
            emptyText="Drop here"
            {onmove}
          >
            {#snippet item(it)}
              <!-- svelte-ignore a11y_no_static_element_interactions -->
              <span class="who" onpointerenter={(ev) => hover(ev, it.label)} onpointerdown={() => tips.hide()}
                >{it.label}</span
              >
            {/snippet}
          </DragList>
          <div class="block" class:dim={pending.value}>{grp.statsBlock}</div>
        </div>
      {/each}
    </div>
  </div>
  <HoverTip tip={tips.tip} />
{/if}
{#if menu}
  <ContextMenu x={menu.x} y={menu.y} items={menu.items} onclose={() => (menu = null)} />
{/if}

<style>
  .scroll {
    flex: 1;
    min-height: 0;
    overflow: auto;
  }
  .cols {
    display: grid;
    grid-auto-flow: column;
    grid-auto-columns: 13.5rem;
    gap: 8px;
    align-items: start;
    min-width: min-content;
  }
  .overall {
    position: sticky;
    left: 0;
    z-index: 2;
    background: var(--sf-bg);
    padding-right: 4px;
    border-right: 1px solid var(--sf-border);
  }
  h4 {
    margin: 0 0 4px;
    font-size: 0.95rem;
  }
  .group :global(.list) {
    min-height: 5rem;
    overflow: visible;
  }
  .who {
    display: block;
    white-space: nowrap;
    overflow: hidden;
    text-overflow: ellipsis;
  }
  .block {
    margin-top: 6px;
    padding: 6px 8px;
    white-space: pre-wrap;
    font-size: 0.85rem;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    background: var(--sf-bg-subtle);
    transition: opacity 0.15s;
  }
  .dim {
    opacity: 0.45;
  }
</style>
