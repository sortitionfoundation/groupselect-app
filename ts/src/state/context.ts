import { getContext, setContext } from "svelte";
import type { GroupSelectApp } from "./app";

const KEY = Symbol("groupselect-app");

export function setApp(app: GroupSelectApp): void {
  setContext(KEY, app);
}

export function getApp(): GroupSelectApp {
  const app = getContext<GroupSelectApp | undefined>(KEY);
  if (!app) throw new Error("GroupSelectApp is not in the Svelte context.");
  return app;
}
