<script lang="ts">
  import { writable } from "svelte/store";
  import { createDraft } from "@sf/base-app";
  import { onDestroy } from "svelte";

  interface Props {
    /** The authoritative weight, 0 to `max` in steps of `step`. */
    value: number;
    label: string;
    max?: number;
    step?: number;
    title?: string;
    /** Commit a weight (debounced while dragging, immediately on release). */
    oncommit: (value: number) => Promise<unknown>;
  }
  let { value, label, max = 0.5, step = 0.05, title, oncommit }: Props = $props();

  const remote = writable(0);
  const snap = (v: number): number => Math.round(v / step) * step;
  const round2 = (v: number): number => Math.round(v * 100) / 100;

  const draft = createDraft<number>({
    remote: { subscribe: remote.subscribe },
    commit: (v) => oncommit(round2(snap(v))),
    equals: (a, b) => Math.abs(a - b) < 1e-9,
  });
  onDestroy(() => draft.dispose());
  $effect(() => {
    remote.set(round2(value));
  });

  let shown = $state(0);
  $effect(() => draft.value.subscribe((v) => (shown = v)));
</script>

<span class="slider" {title}>
  <input
    type="range"
    min="0"
    {max}
    {step}
    aria-label={label}
    value={shown}
    oninput={(ev) => draft.input(round2(snap(ev.currentTarget.valueAsNumber)))}
    onchange={(ev) => draft.change(round2(snap(ev.currentTarget.valueAsNumber)))}
  />
  <output>{shown.toFixed(2)}</output>
</span>

<style>
  .slider {
    display: inline-flex;
    align-items: center;
    gap: 8px;
  }
  input {
    width: 11rem;
    accent-color: var(--sf-accent);
  }
  output {
    min-width: 2.5rem;
    font-variant-numeric: tabular-nums;
  }
</style>
