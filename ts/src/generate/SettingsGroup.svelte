<script lang="ts">
  import { Button } from "@sf/base-app";
  import type { GenerateSettings, SettingKey } from "../api/types";
  import { getApp } from "../state/context";
  import { useView } from "../state/useView.svelte";
  import NumberField from "./NumberField.svelte";
  import ParetoSlider from "./ParetoSlider.svelte";

  const app = getApp();
  const form = useView<GenerateSettings>(app.views, "generate.settings");

  const used = $derived(
    new Set<string>(form.view?.algorithms.find((a) => a.name === form.view?.settings.algorithm)?.used ?? []),
  );
  const hermes = $derived(used.has("pareto_probs"));
  const dream = $derived(used.has("pareto_prob"));

  // The group count follows what is being typed, as in the Qt app.
  let typedSize = $state<string | null>(null);
  const nGroups = $derived.by(() => {
    const v = form.view;
    if (!v || !v.hasData) return null;
    const n = typedSize === null ? v.settings.n_part_per_group : Number(typedSize);
    return Number.isInteger(n) && n >= 1 ? Math.ceil(v.nParticipants / n) : v.nGroups;
  });

  async function set(changes: Partial<Record<SettingKey, number | string>>): Promise<boolean> {
    const done = await app.guard(async () => {
      await app.mutate("generate.setSettings", { changes });
      return true;
    });
    typedSize = null;
    return done === true;
  }

  /** "new" or the id of an existing setup. */
  let target = $state("new");
  $effect(() => {
    const targets = form.view?.setupTargets ?? [];
    if (target !== "new" && !targets.some((s) => String(s.setup_id) === target)) target = "new";
  });

  const run = () => app.generate(target === "new" ? null : Number(target));
</script>

<section class="group" aria-label="Settings">
  <h3>Settings</h3>
  {#if form.view}
    {@const v = form.view}
    <div class="form">
      <span
        class="lbl"
        title="Target number of participants per group. The number of groups is calculated automatically from the number of participants."
        >Group size</span
      >
      <span>
        <NumberField
          label="Group size"
          value={v.settings.n_part_per_group}
          min={1}
          max={1000}
          oncommit={(n) => set({ n_part_per_group: n })}
          ontyping={(t) => (typedSize = t)}
        />
      </span>

      <span
        class="lbl"
        title="Number of groups, calculated automatically as the number of participants divided by the group size, rounded up."
        >Number of groups</span
      >
      <span class="static" data-testid="n-groups">
        {nGroups ?? "(Computed automatically when participants data imported.)"}
      </span>

      <span
        class="lbl"
        title="Number of independent allocations (rounds) to generate in this run, e.g. so participants can be reshuffled for a second session."
        >Number of rounds</span
      >
      <span>
        <NumberField
          label="Number of rounds"
          value={v.settings.n_allocations}
          min={1}
          max={1000}
          oncommit={(n) => set({ n_allocations: n })}
        />
      </span>

      <span
        class="lbl"
        title="Choose whether to file the newly generated round(s) under a new setup, or append them to an existing setup in the Results tab."
        >Target setup</span
      >
      <span>
        <select aria-label="Target setup" bind:value={target} disabled={v.setupTargets.length === 0}>
          <option value="new">Create new setup</option>
          {#each v.setupTargets as s (s.setup_id)}
            <option value={String(s.setup_id)}>{s.name}</option>
          {/each}
        </select>
      </span>

      <span
        class="lbl"
        title="Algorithm used to compute the allocation. Different algorithms trade off diversity, meeting variety, and speed differently, and offer different advanced settings below."
        >Algorithm</span
      >
      <span>
        <select
          aria-label="Algorithm"
          value={v.settings.algorithm}
          onchange={(ev) => void set({ algorithm: ev.currentTarget.value })}
        >
          {#each v.algorithms as a (a.name)}
            <option value={a.name}>{a.name}</option>
          {/each}
        </select>
      </span>

      {#if hermes}
        <span
          class="lbl"
          title="Per-field diversity weight: higher values make the algorithm prioritise diversifying that field more strongly relative to the other Diversify fields."
          >Diversity weights</span
        >
        <span class="sliders" aria-label="Diversity weights">
          {#each v.sliders as s (s.field_id)}
            <span class="row">
              <span class="name" title={s.name}>{s.name}</span>
              <ParetoSlider
                label="Diversity weight of {s.name}"
                value={s.prob}
                max={v.paretoMax}
                title="Diversity weight for this field: higher values make the algorithm prioritise diversifying it more strongly relative to the other Diversify fields."
                oncommit={(prob) => app.guard(() => app.mutate("generate.setPareto", { field_id: s.field_id, prob }))}
              />
            </span>
          {:else}
            <span class="none">No fields to diversify yet.</span>
          {/each}
        </span>
      {:else if dream}
        <span
          class="lbl"
          title="Overall diversity weight: higher values make the algorithm prioritise diversifying across all Diversify fields more strongly, potentially at the cost of other objectives."
          >Diversity weights</span
        >
        <span>
          <ParetoSlider
            label="Diversity weight"
            value={v.settings.pareto_prob}
            max={v.paretoMax}
            title="Overall diversity weight: higher values make the algorithm prioritise diversifying across all Diversify fields more strongly, potentially at the cost of other objectives."
            oncommit={(prob) => app.guard(() => app.mutate("generate.setSettings", { changes: { pareto_prob: prob } }))}
          />
        </span>
      {/if}

      <span class="lbl">Advanced Settings</span>
      <span>
        <Button onclick={() => app.modal.set({ kind: "advanced" })}>Modify</Button>
      </span>
    </div>

    <div class="run">
      <span title="Run the selected algorithm to generate group allocation(s), using the current field settings and manual assignments.">
        <Button variant="primary" disabled={!v.canRun} onclick={run}>Generate Groups!</Button>
      </span>
    </div>
  {/if}
</section>

<style>
  .group {
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    padding: 8px 12px 12px;
    min-width: 0;
  }
  h3 {
    margin: 0 0 8px;
    font-size: 0.95rem;
  }
  .form {
    display: grid;
    grid-template-columns: max-content 1fr;
    gap: 8px 16px;
    align-items: center;
  }
  .lbl {
    cursor: help;
  }
  .static {
    color: var(--sf-fg-muted);
  }
  select {
    font: inherit;
    padding: 4px 6px;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    background: var(--sf-bg);
    color: var(--sf-fg);
    max-width: 100%;
  }
  .sliders {
    display: flex;
    flex-direction: column;
    gap: 4px;
    max-height: 11rem;
    overflow: auto;
    padding: 2px;
  }
  .row {
    display: flex;
    align-items: center;
    gap: 10px;
  }
  .name {
    width: 8rem;
    overflow: hidden;
    text-overflow: ellipsis;
    white-space: nowrap;
  }
  .none {
    color: var(--sf-fg-muted);
    font-style: italic;
  }
  .run {
    margin-top: 14px;
    display: flex;
    justify-content: center;
  }
</style>
