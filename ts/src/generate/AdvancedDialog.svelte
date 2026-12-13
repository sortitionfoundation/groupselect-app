<script lang="ts">
  import { Button, Modal, RpcError } from "@sf/base-app";
  import type { GenerateSettings, SettingKey } from "../api/types";
  import { getApp } from "../state/context";
  import { useView } from "../state/useView.svelte";

  const app = getApp();
  const form = useView<GenerateSettings>(app.views, "generate.settings");

  interface Row {
    key: SettingKey;
    label: string;
    tip: string;
    min: number;
  }
  const ROWS: Row[] = [
    {
      key: "n_attempts",
      label: "Number of attempts:",
      min: 1,
      tip: "How many independent attempts the algorithm makes, keeping the best result. More attempts can improve the outcome at the cost of longer runtime.",
    },
    {
      key: "seed",
      label: "Random number seed:",
      min: 0,
      tip: "Seed for the random number generator. Using the same seed with the same inputs reproduces the same result.",
    },
    {
      key: "swap_rounds",
      label: "Swap rounds:",
      min: 1,
      tip: "Number of local-search rounds spent swapping participants between groups to improve the result. Higher values can improve quality at the cost of longer runtime.",
    },
    {
      key: "cluster_tables",
      label: "Cluster tables:",
      min: 1,
      tip: "How many extra groups, beyond the minimum required to seat them, participants sharing a Cluster value may be spread across. Lower values keep them more concentrated.",
    },
  ];

  /** What was typed; `undefined` until the user edits (then the engine's value shows). */
  let typed = $state<Partial<Record<SettingKey, string>>>({});
  let errors = $state<Partial<Record<string, string>>>({});

  const text = (key: SettingKey): string => typed[key] ?? String(form.view?.settings[key] ?? "");
  const enabled = (key: SettingKey): boolean => {
    const v = form.view;
    return Boolean(v?.algorithms.find((a) => a.name === v.settings.algorithm)?.used.includes(key));
  };

  async function ok() {
    const v = form.view;
    if (!v) return;
    const changes: Partial<Record<SettingKey, number>> = {};
    const bad: Record<string, string> = {};
    for (const row of ROWS) {
      const t = typed[row.key];
      if (t === undefined) continue;
      const n = Number(t.trim());
      if (t.trim() === "" || !Number.isInteger(n) || n < row.min) {
        bad[row.key] = `Enter a whole number of ${row.min} or more.`;
      } else if (n !== v.settings[row.key]) changes[row.key] = n;
    }
    errors = bad;
    if (Object.keys(bad).length) return;
    if (Object.keys(changes).length === 0) return app.closeModal();
    try {
      await app.mutate("generate.setSettings", { changes });
      app.closeModal();
    } catch (ex) {
      if (ex instanceof RpcError && ex.kind === "validation" && ex.fieldErrors.length) {
        errors = Object.fromEntries(ex.fieldErrors.map((e) => [e.field, e.message]));
      } else await app.guard(() => Promise.reject(ex));
    }
  }
</script>

<Modal title="Advanced settings" width="30rem" onclose={() => app.closeModal()}>
  {#if form.view}
    <p class="note">Only settings used by the {form.view.settings.algorithm} algorithm can be changed.</p>
    <div class="form">
      {#each ROWS as row (row.key)}
        <label title={row.tip} class:off={!enabled(row.key)}>
          <span>{row.label}</span>
          <input
            type="text"
            inputmode="numeric"
            disabled={!enabled(row.key)}
            aria-invalid={errors[row.key] ? "true" : undefined}
            value={text(row.key)}
            oninput={(ev) => (typed[row.key] = ev.currentTarget.value)}
            onkeydown={(ev) => ev.key === "Enter" && ok()}
          />
          {#if errors[row.key]}<span class="err">{errors[row.key]}</span>{/if}
        </label>
      {/each}
    </div>
  {/if}
  {#snippet footer()}
    <Button onclick={() => app.closeModal()}>Cancel</Button>
    <Button variant="primary" onclick={ok}>OK</Button>
  {/snippet}
</Modal>

<style>
  .note {
    margin: 0 0 10px;
    color: var(--sf-fg-muted);
    font-size: 0.9rem;
  }
  .form {
    display: grid;
    gap: 10px;
  }
  label {
    display: grid;
    grid-template-columns: 12rem 1fr;
    align-items: center;
    gap: 4px 8px;
  }
  label.off {
    opacity: 0.55;
  }
  input {
    font: inherit;
    padding: 4px 8px;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    background: var(--sf-bg);
    color: var(--sf-fg);
  }
  input[aria-invalid="true"] {
    border-color: var(--sf-danger);
  }
  .err {
    grid-column: 2;
    color: var(--sf-danger);
    font-size: 0.85rem;
  }
</style>
