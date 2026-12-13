<script lang="ts">
  interface Props {
    /** The authoritative value (from the engine). */
    value: number;
    min?: number;
    max?: number;
    label: string;
    disabled?: boolean;
    title?: string;
    /** Commit a changed, valid value; resolves when the engine has answered. */
    oncommit: (value: number) => Promise<unknown> | void;
    /** Every keystroke, with the text as typed (for live estimates). */
    ontyping?: (text: string) => void;
    error?: string | null;
  }
  let { value, min = 1, max, label, disabled = false, title, oncommit, ontyping, error = null }: Props = $props();

  let text = $state("");
  let el: HTMLInputElement | undefined = $state();
  $effect(() => {
    text = String(value);
  });

  function parse(): number | null {
    const t = text.trim();
    if (!/^-?\d+$/.test(t)) return null;
    const n = Number(t);
    return n >= min && (max === undefined || n <= max) ? n : null;
  }

  const invalid = $derived(text.trim() !== String(value) && parse() === null);

  /** Show the engine's value again (also in the DOM: Svelte skips writes when the state is unchanged). */
  function revert() {
    text = String(value);
    if (el) el.value = text;
  }

  async function commit() {
    const n = parse();
    if (n === null) {
      revert();
      ontyping?.(String(value));
      return;
    }
    if (n === value) return;
    try {
      await oncommit(n);
    } finally {
      // Only if the user has not started typing something else meanwhile.
      if (text.trim() === String(n)) revert();
    }
  }
</script>

<input
  type="text"
  inputmode="numeric"
  aria-label={label}
  aria-invalid={invalid || error ? "true" : undefined}
  {title}
  {disabled}
  bind:this={el}
  bind:value={text}
  oninput={() => ontyping?.(text)}
  onchange={commit}
  onkeydown={(ev) => ev.key === "Enter" && commit()}
/>
{#if error}<span class="err">{error}</span>{/if}

<style>
  input {
    font: inherit;
    width: 7rem;
    padding: 4px 8px;
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    background: var(--sf-bg);
    color: var(--sf-fg);
  }
  input[aria-invalid="true"] {
    border-color: var(--sf-danger);
  }
  input:disabled {
    opacity: 0.5;
  }
  .err {
    margin-left: 8px;
    color: var(--sf-danger);
    font-size: 0.85rem;
  }
</style>
