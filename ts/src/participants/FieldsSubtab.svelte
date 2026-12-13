<script lang="ts">
  import { Button } from "@sf/base-app";
  import type { ParticipantsFields, ParticipantsTerms } from "../api/types";
  import { getApp } from "../state/context";
  import { useView } from "../state/useView.svelte";

  const app = getApp();
  const fields = useView<ParticipantsFields>(app.views, "participants.fields");

  let selected = $state<number | null>(null);
  // A disabled column (or a new project) may take the selection with it.
  $effect(() => {
    const list = fields.view?.fields;
    if (list && selected !== null && !list.some((f) => f.field_id === selected)) selected = null;
  });
  const terms = useView<ParticipantsTerms>(app.views, "participants.terms", () =>
    selected === null ? null : { field_id: selected },
  );

  async function commit(found: string, used: string, current: string) {
    if (selected === null || used === current) return;
    const field_id = selected;
    await app.guard(() => app.mutate("participants.setTerm", { field_id, found, used }));
  }

  async function reset() {
    if (selected === null) return;
    const field_id = selected;
    await app.guard(() => app.mutate("participants.resetTerms", { field_id }));
  }
</script>

<div class="split">
  <section class="list" aria-label="Fields">
    <p class="hint">Imported data columns. Select a field to view and edit its term mapping.</p>
    <ul role="listbox" aria-label="Imported data columns">
      {#each fields.view?.fields ?? [] as f (f.field_id)}
        <li role="presentation">
          <button
            role="option"
            aria-selected={selected === f.field_id}
            class:active={selected === f.field_id}
            onclick={() => (selected = f.field_id)}
          >
            {f.name}
            {#if f.name !== f.excel}<span class="excel">{f.excel}</span>{/if}
          </button>
        </li>
      {/each}
    </ul>
  </section>

  <section class="terms" aria-label="Terms">
    <p class="hint">
      Normalise the raw values found in the selected field by mapping them to a common term, e.g. mapping both
      "M" and "Male" to "Male".
    </p>
    {#if selected === null}
      <p class="empty">Select a field on the left.</p>
    {:else if terms.view}
      <div class="scroll">
        <table>
          <thead>
            <tr><th>Terms found</th><th>Term usage</th></tr>
          </thead>
          <tbody>
            {#each terms.view.terms as t (t.found)}
              <tr>
                <td class:blank={t.found === ""}>{t.found === "" ? "(empty)" : t.found}</td>
                <td>
                  <input
                    type="text"
                    aria-label="Term used for {t.found === '' ? '(empty)' : t.found}"
                    value={t.used}
                    placeholder="(empty)"
                    onchange={(ev) => void commit(t.found, ev.currentTarget.value, t.used)}
                  />
                </td>
              </tr>
            {/each}
          </tbody>
        </table>
      </div>
      <div class="actions">
        <Button onclick={reset}>Reset terms</Button>
      </div>
    {/if}
  </section>
</div>

<style>
  .split {
    flex: 1;
    min-height: 0;
    display: grid;
    grid-template-columns: minmax(12rem, 20rem) 1fr;
    gap: 12px;
  }
  @media (max-width: 700px) {
    .split {
      grid-template-columns: 1fr;
      grid-template-rows: minmax(8rem, 35%) 1fr;
    }
  }
  section {
    min-height: 0;
    min-width: 0;
    display: flex;
    flex-direction: column;
    gap: 6px;
  }
  .hint {
    margin: 0;
    color: var(--sf-fg-muted);
    font-size: 0.9rem;
  }
  .empty {
    color: var(--sf-fg-muted);
    font-style: italic;
  }
  ul {
    flex: 1;
    min-height: 0;
    overflow: auto;
    margin: 0;
    padding: 4px;
    list-style: none;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
  }
  li button {
    display: flex;
    justify-content: space-between;
    width: 100%;
    font: inherit;
    text-align: left;
    padding: 4px 8px;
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
  .excel {
    opacity: 0.6;
    font-size: 0.8rem;
  }
  .scroll {
    flex: 1;
    min-height: 0;
    overflow: auto;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
  }
  table {
    width: 100%;
    border-collapse: collapse;
  }
  th {
    position: sticky;
    top: 0;
    text-align: left;
    background: var(--sf-bg-subtle);
    padding: 4px 8px;
    border-bottom: 1px solid var(--sf-border);
  }
  td {
    padding: 2px 8px;
    border-bottom: 1px solid var(--sf-border);
    width: 50%;
  }
  td.blank {
    color: var(--sf-fg-muted);
  }
  input {
    width: 100%;
    box-sizing: border-box;
    font: inherit;
    padding: 3px 6px;
    border: 1px solid transparent;
    border-radius: 4px;
    background: transparent;
    color: var(--sf-fg);
  }
  input:hover,
  input:focus {
    border-color: var(--sf-border);
    background: var(--sf-bg);
  }
  .actions {
    display: flex;
    justify-content: flex-end;
  }
</style>
