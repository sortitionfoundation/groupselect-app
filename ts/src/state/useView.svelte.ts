/** Bridge from the `ViewStore` to Svelte runes. */
import type { View, ViewState, ViewStore } from "@sf/base-app";

type Params = Record<string, unknown> | undefined;

export interface UseView<V extends View> {
  /** The latest accepted snapshot (kept while a refetch runs); `null` before the first. */
  readonly view: V | null;
  /** A mutation invalidated it and a refetch is pending. */
  readonly stale: boolean;
  readonly status: ViewState<V>["status"];
  readonly error: ViewState<V>["error"];
}

/**
 * Subscribe to a view for as long as the calling component lives. `params`
 * is a function so the subscription follows reactive inputs (e.g. the
 * selected field); return `null` to unsubscribe (nothing to show yet).
 */
export function useView<V extends View>(
  views: ViewStore,
  key: string,
  params?: () => Params | null,
): UseView<V> {
  let state = $state.raw<ViewState<V>>({ status: "idle", view: null, stale: false, error: null });
  $effect(() => {
    const p = params ? params() : undefined;
    if (p === null) {
      state = { status: "idle", view: null, stale: false, error: null };
      return;
    }
    return views.view<V>(key, p).subscribe((s) => (state = s));
  });
  return {
    get view() {
      return state.view;
    },
    get stale() {
      return state.stale;
    },
    get status() {
      return state.status;
    },
    get error() {
      return state.error;
    },
  };
}

/** A store's value as a rune (for `Readable`s that are not views). */
export function useStore<T>(store: { subscribe: (run: (v: T) => void) => () => void }, initial: T): { readonly value: T } {
  let value = $state.raw<T>(initial);
  $effect(() => store.subscribe((v) => (value = v)));
  return {
    get value() {
      return value;
    },
  };
}
