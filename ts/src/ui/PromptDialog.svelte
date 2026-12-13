<script lang="ts">
  import { untrack } from "svelte";
  import { Button, Modal } from "@sf/base-app";

  interface Props {
    title: string;
    label: string;
    initial: string;
    confirmLabel: string;
    allowEmpty: boolean;
    onanswer: (value: string | null) => void;
  }
  let { title, label, initial, confirmLabel, allowEmpty, onanswer }: Props = $props();

  let value = $state(untrack(() => initial));
  const valid = $derived(allowEmpty || value.trim() !== "");

  function submit(ev: Event) {
    ev.preventDefault();
    if (valid) onanswer(value);
  }
</script>

<Modal {title} width="26rem" onclose={() => onanswer(null)}>
  <form onsubmit={submit} id="prompt-form">
    <label class="field">
      <span>{label}</span>
      <input type="text" bind:value data-autofocus />
    </label>
  </form>
  {#snippet footer()}
    <Button onclick={() => onanswer(null)}>Cancel</Button>
    <Button variant="primary" type="submit" disabled={!valid} onclick={submit}>{confirmLabel}</Button>
  {/snippet}
</Modal>

<style>
  .field {
    display: flex;
    flex-direction: column;
    gap: 4px;
  }
  input {
    font: inherit;
    padding: 6px 8px;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    background: var(--sf-bg);
    color: var(--sf-fg);
  }
</style>
