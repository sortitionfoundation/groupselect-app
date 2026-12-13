<script lang="ts">
  interface Props {
    tip: { text: string; x: number; y: number } | null;
  }
  let { tip }: Props = $props();
</script>

{#if tip}
  <div class="tip" style:left="{tip.x}px" style:top="{tip.y}px" role="tooltip">{tip.text}</div>
{/if}

<style>
  .tip {
    position: fixed;
    z-index: 1800;
    max-width: 24rem;
    white-space: pre-line;
    padding: 6px 10px;
    border-radius: var(--sf-radius);
    background: var(--sf-bg);
    color: var(--sf-fg);
    border: 1px solid var(--sf-border);
    box-shadow: var(--sf-shadow);
    font-family: var(--sf-font);
    font-size: 0.85rem;
    pointer-events: none;
  }
</style>
