<script lang="ts">
  import { Button } from "@sf/base-app";
  import type { GenerateManuals } from "../api/types";
  import { getApp } from "../state/context";
  import { useView } from "../state/useView.svelte";

  const app = getApp();
  const manuals = useView<GenerateManuals>(app.views, "generate.manuals");

  let selected = $state<number | null>(null);
  $effect(() => {
    if (selected !== null && !manuals.view?.manuals.some((m) => m.participant === selected)) selected = null;
  });

  async function remove() {
    if (selected === null) return;
    const participant = selected;
    await app.guard(() => app.mutate("generate.removeManual", { participant }));
  }
</script>

<section class="group" aria-label="Manual assignments"
  title="Pre-assign specific participants to specific groups before generating; these placements are never changed by the algorithm."
>
  <h3>Manual assignments</h3>
  <ul
    role="listbox"
    aria-label="Manual assignments"
    title="Participants pre-assigned to a specific group. These assignments are honored by the algorithm and never moved."
  >
    {#each manuals.view?.manuals ?? [] as m (m.participant)}
      <li role="presentation">
        <button
          role="option"
          aria-selected={selected === m.participant}
          class:active={selected === m.participant}
          onclick={() => (selected = m.participant)}>{m.text}</button
        >
      </li>
    {:else}
      <li class="empty">None</li>
    {/each}
  </ul>
  <div class="buttons">
    <Button
      onclick={() => app.modal.set({ kind: "manual" })}
      disabled={!manuals.view || manuals.view.allocatables.length === 0}>Add</Button
    >
    <Button onclick={remove} disabled={selected === null}>Delete</Button>
  </div>
</section>

<style>
  .group {
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    padding: 8px 12px 10px;
    min-width: 0;
  }
  h3 {
    margin: 0 0 6px;
    font-size: 0.95rem;
  }
  ul {
    margin: 0 0 8px;
    padding: 4px;
    list-style: none;
    min-height: 6rem;
    max-height: 14rem;
    overflow: auto;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
  }
  li button {
    display: block;
    width: 100%;
    font: inherit;
    text-align: left;
    padding: 3px 8px;
    border: 0;
    border-radius: 4px;
    background: none;
    color: inherit;
    cursor: pointer;
  }
  li button:hover {
    background: var(--sf-bg-hover);
  }
  li button.active {
    background: var(--sf-accent);
    color: var(--sf-accent-fg);
  }
  .empty {
    padding: 3px 8px;
    color: var(--sf-fg-muted);
    font-style: italic;
  }
  .buttons {
    display: flex;
    gap: 8px;
  }
</style>
