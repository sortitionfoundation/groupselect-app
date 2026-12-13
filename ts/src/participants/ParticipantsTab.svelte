<script lang="ts">
  import DataSubtab from "./DataSubtab.svelte";
  import FieldsSubtab from "./FieldsSubtab.svelte";

  type Sub = "data" | "fields";
  let sub = $state<Sub>("data");
  const subs: Array<{ id: Sub; label: string }> = [
    { id: "data", label: "Data" },
    { id: "fields", label: "Fields" },
  ];
</script>

<div class="tab">
  <div class="subtabs" role="tablist" aria-label="Participants">
    {#each subs as s (s.id)}
      <button
        role="tab"
        aria-selected={sub === s.id}
        class:active={sub === s.id}
        onclick={() => (sub = s.id)}>{s.label}</button
      >
    {/each}
  </div>
  <div class="body">
    {#if sub === "data"}<DataSubtab />{:else}<FieldsSubtab />{/if}
  </div>
</div>

<style>
  .tab {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
  }
  .subtabs {
    display: flex;
    gap: 2px;
    padding: 6px 8px 0;
    border-bottom: 1px solid var(--sf-border);
  }
  .subtabs button {
    font: inherit;
    padding: 4px 14px;
    border: 1px solid transparent;
    border-bottom: 0;
    border-radius: var(--sf-radius) var(--sf-radius) 0 0;
    background: none;
    color: var(--sf-fg-muted);
    cursor: pointer;
  }
  .subtabs button.active {
    color: var(--sf-fg);
    border-color: var(--sf-border);
    background: var(--sf-bg);
    margin-bottom: -1px;
  }
  .body {
    flex: 1;
    min-height: 0;
    display: flex;
    flex-direction: column;
    padding: 8px;
  }
</style>
