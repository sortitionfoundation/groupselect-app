<script module lang="ts">
  export interface ContextItem {
    label: string;
    onselect: () => void;
    disabled?: boolean;
    danger?: boolean;
  }
</script>

<script lang="ts">
  interface Props {
    x: number;
    y: number;
    items: ContextItem[];
    onclose: () => void;
  }
  let { x, y, items, onclose }: Props = $props();

  let menu: HTMLUListElement | undefined = $state();
  // Keep the menu on screen.
  let left = $state(0);
  let top = $state(0);
  $effect(() => {
    const w = menu?.offsetWidth ?? 0;
    const h = menu?.offsetHeight ?? 0;
    left = Math.max(0, Math.min(x, window.innerWidth - w - 4));
    top = Math.max(0, Math.min(y, window.innerHeight - h - 4));
    menu?.querySelector<HTMLElement>("button:not([disabled])")?.focus();
  });

  function onwindowpointerdown(ev: PointerEvent) {
    if (menu && !menu.contains(ev.target as Node)) onclose();
  }
  function onkeydown(ev: KeyboardEvent) {
    if (ev.key === "Escape") {
      ev.stopPropagation();
      onclose();
    } else if (ev.key === "ArrowDown" || ev.key === "ArrowUp") {
      ev.preventDefault();
      const buttons = [...(menu?.querySelectorAll<HTMLElement>("button:not([disabled])") ?? [])];
      const at = buttons.indexOf(document.activeElement as HTMLElement);
      const next = ev.key === "ArrowDown" ? (at + 1) % buttons.length : (at - 1 + buttons.length) % buttons.length;
      buttons[next]?.focus();
    }
  }
</script>

<svelte:window onpointerdown={onwindowpointerdown} {onkeydown} />

<ul class="menu" role="menu" bind:this={menu} style:left="{left}px" style:top="{top}px">
  {#each items as item (item.label)}
    <li role="none">
      <button
        role="menuitem"
        class:danger={item.danger}
        disabled={item.disabled}
        onclick={() => {
          onclose();
          item.onselect();
        }}>{item.label}</button
      >
    </li>
  {/each}
</ul>

<style>
  .menu {
    position: fixed;
    z-index: 1500;
    min-width: 11rem;
    max-height: min(24rem, 70vh);
    overflow: auto;
    margin: 0;
    padding: 4px;
    list-style: none;
    background: var(--sf-bg);
    color: var(--sf-fg);
    border: 1px solid var(--sf-border);
    border-radius: var(--sf-radius);
    box-shadow: var(--sf-shadow);
    font-family: var(--sf-font);
  }
  button {
    display: block;
    width: 100%;
    text-align: left;
    font: inherit;
    padding: 5px 10px;
    border: 0;
    border-radius: 4px;
    background: none;
    color: inherit;
    cursor: pointer;
  }
  button:hover:not(:disabled),
  button:focus-visible {
    background: var(--sf-bg-hover);
    outline: none;
  }
  button:disabled {
    opacity: 0.5;
    cursor: default;
  }
  .danger {
    color: var(--sf-danger);
  }
</style>
