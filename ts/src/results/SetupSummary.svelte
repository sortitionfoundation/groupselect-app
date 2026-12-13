<script lang="ts">
  import type { SetupSummary } from "../api/types";
  import { getApp } from "../state/context";
  import { useView } from "../state/useView.svelte";

  interface Props {
    setupId: number;
  }
  let { setupId }: Props = $props();

  const app = getApp();
  const summary = useView<SetupSummary>(app.views, "results.summary", () => ({ setup_id: setupId }));
</script>

{#if summary.view}
  {@const s = summary.view}
  <div class="scroll" class:stale={summary.stale}>
    <h3>{s.name}</h3>
    {#if s.empty}
      <p class="empty">This setup has no rounds any more.</p>
    {:else}
      <table aria-label="Setup summary">
        <thead>
          <tr>
            <th></th>
            {#each s.columns as c (c.allocation_id ?? "all")}<th>{c.title}</th>{/each}
          </tr>
        </thead>
        <tbody>
          <tr>
            <th scope="row">Statistics</th>
            {#each s.statsRow as cell, i (i)}<td>{cell}</td>{/each}
          </tr>
          <tr>
            <th scope="row">Metrics</th>
            {#each s.metricsRow as cell, i (i)}<td>{cell}</td>{/each}
          </tr>
        </tbody>
      </table>
    {/if}
  </div>
{/if}

<style>
  .scroll {
    overflow: auto;
    flex: 1;
    min-height: 0;
  }
  .stale {
    opacity: 0.6;
  }
  h3 {
    margin: 0 0 8px;
  }
  .empty {
    color: var(--sf-fg-muted);
  }
  table {
    border-collapse: collapse;
  }
  th,
  td {
    border: 1px solid var(--sf-border);
    padding: 6px 10px;
    vertical-align: top;
    text-align: left;
    white-space: pre-wrap;
    min-width: 11rem;
  }
  thead th,
  tbody th {
    background: var(--sf-bg-subtle);
  }
  tbody th {
    min-width: 6rem;
  }
</style>
