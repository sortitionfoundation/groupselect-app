<script lang="ts">
  import { Button } from "@sf/base-app";
  import type { ResultsTree } from "../api/types";
  import { getApp } from "../state/context";
  import { useView } from "../state/useView.svelte";
  import ContextMenu, { type ContextItem } from "../ui/ContextMenu.svelte";
  import ResultGrid from "./ResultGrid.svelte";
  import SetupSummary from "./SetupSummary.svelte";

  const app = getApp();
  const tree = useView<ResultsTree>(app.views, "results.tree");

  interface Node {
    setupId: number;
    allocationId: number | null;
  }
  const selected = $derived(tree.view?.selected ?? null);

  const nameOf = (n: Node): string => {
    const setup = tree.view?.setups.find((s) => s.setup_id === n.setupId);
    if (!setup) return "";
    return n.allocationId === null
      ? setup.name
      : (setup.allocations.find((a) => a.allocation_id === n.allocationId)?.name ?? "");
  };

  const select = (n: Node) =>
    app.guard(() => app.mutate("results.select", { setup_id: n.setupId, allocation_id: n.allocationId }));

  async function rename(n: Node) {
    const name = await app.prompt({ title: "Rename", label: "Name:", initial: nameOf(n), confirmLabel: "Rename" });
    if (name === null) return;
    await app.guard(() =>
      app.mutate("results.rename", { setup_id: n.setupId, allocation_id: n.allocationId, name }),
    );
  }

  async function remove(n: Node) {
    const question =
      n.allocationId === null
        ? `Delete setup "${nameOf(n)}" and all its rounds?`
        : `Delete round "${nameOf(n)}"?`;
    const answer = await app.dialogs.confirm({
      title: "Confirm delete",
      message: question,
      buttons: [
        { id: "yes", label: "Delete", variant: "danger" },
        { id: "no", label: "Cancel" },
      ],
      cancelId: "no",
    });
    if (answer !== "yes") return;
    await app.guard(() => app.mutate("results.delete", { setup_id: n.setupId, allocation_id: n.allocationId }));
  }

  let menu = $state<{ x: number; y: number; items: ContextItem[] } | null>(null);
  function contextMenu(ev: MouseEvent, n: Node) {
    ev.preventDefault();
    void select(n);
    menu = {
      x: ev.clientX,
      y: ev.clientY,
      items: [
        { label: "Rename", onselect: () => void rename(n) },
        { label: "Delete", danger: true, onselect: () => void remove(n) },
      ],
    };
  }

  const isSelected = (n: Node): boolean =>
    selected !== null && selected.setup_id === n.setupId && selected.allocation_id === n.allocationId;

  /** Arrow keys walk the visible nodes. */
  function onkeydown(ev: KeyboardEvent) {
    if (ev.key !== "ArrowDown" && ev.key !== "ArrowUp") return;
    const nodes: Node[] = (tree.view?.setups ?? []).flatMap((s) => [
      { setupId: s.setup_id, allocationId: null },
      ...s.allocations.map((a) => ({ setupId: s.setup_id, allocationId: a.allocation_id })),
    ]);
    if (nodes.length === 0) return;
    ev.preventDefault();
    const at = nodes.findIndex(isSelected);
    const next = Math.max(0, Math.min(nodes.length - 1, at + (ev.key === "ArrowDown" ? 1 : -1)));
    const n = nodes[next]!;
    void select(n).then(() =>
      queueMicrotask(() =>
        document
          .querySelector<HTMLElement>(`[data-node="${n.setupId}:${n.allocationId ?? ""}"]`)
          ?.focus(),
      ),
    );
  }
</script>

<div class="results">
  <aside>
    <!-- svelte-ignore a11y_no_noninteractive_element_to_interactive_role -->
    <ul
      class="tree"
      role="tree"
      aria-label="Setups and rounds"
      title="Setups (allocation runs) and their rounds. Select a setup to see its summary, or a round to see its group table. Right-click to rename or delete."
      {onkeydown}
    >
      {#each tree.view?.setups ?? [] as setup (setup.setup_id)}
        {@const sn = { setupId: setup.setup_id, allocationId: null }}
        <li role="treeitem" aria-expanded="true" aria-selected={isSelected(sn)}>
          <button
            class="node setup"
            class:active={isSelected(sn)}
            data-node="{setup.setup_id}:"
            onclick={() => select(sn)}
            oncontextmenu={(ev) => contextMenu(ev, sn)}>{setup.name}</button
          >
          <ul role="group">
            {#each setup.allocations as a (a.allocation_id)}
              {@const an = { setupId: setup.setup_id, allocationId: a.allocation_id }}
              <li role="treeitem" aria-selected={isSelected(an)}>
                <button
                  class="node"
                  class:active={isSelected(an)}
                  data-node="{setup.setup_id}:{a.allocation_id}"
                  onclick={() => select(an)}
                  oncontextmenu={(ev) => contextMenu(ev, an)}>{a.name}</button
                >
              </li>
            {/each}
          </ul>
        </li>
      {:else}
        <li class="none">No results yet. Generate groups on the Generate tab.</li>
      {/each}
    </ul>
    <div class="buttons">
      <span title="Rename the currently selected setup or round.">
        <Button
          disabled={!selected}
          onclick={() => selected && rename({ setupId: selected.setup_id, allocationId: selected.allocation_id })}
          >Rename</Button
        >
      </span>
      <span title="Delete the currently selected setup (and all its rounds) or just the selected round.">
        <Button
          variant="danger"
          disabled={!selected}
          onclick={() => selected && remove({ setupId: selected.setup_id, allocationId: selected.allocation_id })}
          >Delete</Button
        >
      </span>
    </div>
  </aside>

  <section class="pane">
    {#if !selected}
      <p class="empty">Select a setup or one of its rounds on the left.</p>
    {:else if selected.allocation_id === null}
      {#key selected.setup_id}
        <SetupSummary setupId={selected.setup_id} />
      {/key}
    {:else}
      {#key `${selected.setup_id}:${selected.allocation_id}`}
        <ResultGrid setupId={selected.setup_id} allocationId={selected.allocation_id} />
      {/key}
    {/if}
  </section>
</div>

{#if menu}
  <ContextMenu x={menu.x} y={menu.y} items={menu.items} onclose={() => (menu = null)} />
{/if}

<style>
  .results {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: minmax(11rem, 16rem) 1fr;
    gap: 10px;
    padding: 10px;
  }
  @media (max-width: 700px) {
    .results {
      grid-template-columns: 1fr;
      grid-template-rows: minmax(8rem, 30%) 1fr;
    }
  }
  aside {
    min-height: 0;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 8px;
  }
  .tree,
  .tree ul {
    margin: 0;
    padding: 0;
    list-style: none;
  }
  .tree {
    flex: 1;
    min-height: 0;
    overflow: auto;
    padding: 4px;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
  }
  .tree ul {
    margin-left: 14px;
  }
  .node {
    display: block;
    width: 100%;
    text-align: left;
    font: inherit;
    padding: 3px 8px;
    border: 0;
    border-radius: 4px;
    background: none;
    color: inherit;
    cursor: pointer;
  }
  .node.setup {
    font-weight: 600;
  }
  .node:hover {
    background: var(--sf-bg-hover);
  }
  .node.active {
    background: var(--sf-accent);
    color: var(--sf-accent-fg);
  }
  .none {
    padding: 4px 8px;
    color: var(--sf-fg-muted);
    font-style: italic;
  }
  .buttons {
    display: flex;
    gap: 8px;
  }
  .pane {
    min-width: 0;
    min-height: 0;
    display: flex;
    flex-direction: column;
    overflow: auto;
  }
  .empty {
    margin: auto;
    color: var(--sf-fg-muted);
  }
</style>
