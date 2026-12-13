<script lang="ts">
  import { Button, Modal } from "@sf/base-app";
  import type { GenerateManuals } from "../api/types";
  import { getApp } from "../state/context";
  import { useView } from "../state/useView.svelte";

  const app = getApp();
  const manuals = useView<GenerateManuals>(app.views, "generate.manuals");

  let participant = $state<number | null>(null);
  let group = $state<number | null>(null);
  $effect(() => {
    const v = manuals.view;
    if (!v) return;
    if (participant === null || !v.allocatables.some((p) => p.participant === participant))
      participant = v.allocatables[0]?.participant ?? null;
    if (group === null || !v.groups.some((g) => g.group === group)) group = v.groups[0]?.group ?? null;
  });

  async function add() {
    if (participant === null || group === null) return;
    const p = participant;
    const g = group;
    const done = await app.guard(async () => {
      await app.mutate("generate.addManual", { participant: p, group: g });
      return true;
    });
    if (done) app.closeModal();
  }
</script>

<Modal title="Add manual assignment" width="26rem" onclose={() => app.closeModal()}>
  <div class="form">
    <label>
      <span title="The participant to place; those already assigned are not offered.">Person:</span>
      <select bind:value={participant} data-autofocus>
        {#each manuals.view?.allocatables ?? [] as p (p.participant)}
          <option value={p.participant}>{p.label}</option>
        {/each}
      </select>
    </label>
    <label>
      <span title="The group the participant is placed in.">Group:</span>
      <select bind:value={group}>
        {#each manuals.view?.groups ?? [] as g (g.group)}
          <option value={g.group}>{g.label}</option>
        {/each}
      </select>
    </label>
  </div>
  {#snippet footer()}
    <Button onclick={() => app.closeModal()}>Cancel</Button>
    <Button variant="primary" disabled={participant === null || group === null} onclick={add}>OK</Button>
  {/snippet}
</Modal>

<style>
  .form {
    display: grid;
    gap: 10px;
  }
  label {
    display: grid;
    grid-template-columns: 5rem 1fr;
    align-items: center;
    gap: 8px;
  }
  select {
    font: inherit;
    padding: 4px 6px;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    background: var(--sf-bg);
    color: var(--sf-fg);
    min-width: 0;
  }
</style>
