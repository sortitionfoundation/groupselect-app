import { describe, expect, it } from "vitest";
import { flattenActions, isEnabled, type MenuSpec } from "@sf/base-app";
import { buildMenus, type MenuInputs } from "../src/menus";
import type { GroupSelectApp } from "../src/state/app";

const inputs = (over: Partial<MenuInputs> = {}): MenuInputs => ({
  recent: [],
  canReopen: false,
  catalog: null,
  hasData: false,
  canRepeatExport: false,
  ...over,
});
const build = (over?: Partial<MenuInputs>): MenuSpec[] => buildMenus({} as GroupSelectApp, inputs(over));
const action = (menus: MenuSpec[], id: string) => flattenActions(menus).find((a) => a.id === id)!;

describe("menus", () => {
  it("mirrors the Qt app's Project / Data / Help menus", () => {
    expect(build().map((m) => m.label)).toEqual(["Project", "Data", "Help"]);
    const labels = (id: string) => build().find((m) => m.id === id)!.items.map((i) => ("label" in i ? i.label : "-"));
    expect(labels("project")).toEqual(["New", "Open…", "-", "Save", "Save as…", "-", "Close", "Quit"]);
    expect(labels("data")).toEqual(["Import file…", "Update import", "-", "Load example", "-", "Export as…", "Export"]);
  });

  it("keeps the shortcuts and never repeats one", () => {
    const keys = flattenActions(build()).flatMap((a) => (a.shortcut ? [a.shortcut] : []));
    expect(keys).toEqual(["Ctrl+N", "Ctrl+O", "Ctrl+S", "Ctrl+Shift+S", "Ctrl+W", "Ctrl+Q", "Ctrl+I", "Shift+F5", "Ctrl+E", "Ctrl+Shift+E"]);
    expect(new Set(keys).size).toBe(keys.length);
  });

  it("only New, Open, Quit and About work without a project", () => {
    const closed = { open: false, busy: false };
    const usable = flattenActions(build())
      .filter((a) => isEnabled(a, closed))
      .map((a) => a.id);
    expect(usable).toEqual(["new", "open", "quit", "about"]);
  });

  it("offers Export as/Update import once there is data, and Export after a first export", () => {
    const open = { open: true, busy: false };
    const enabled = (over: Partial<MenuInputs>, id: string) => isEnabled(action(build(over), id), open);
    expect(enabled({}, "export-as")).toBe(false);
    expect(enabled({}, "update")).toBe(false);
    expect(enabled({ hasData: true }, "export-as")).toBe(true);
    expect(enabled({ hasData: true }, "update")).toBe(true);
    expect(enabled({ hasData: true }, "export")).toBe(false);
    expect(enabled({ hasData: true, canRepeatExport: true }, "export")).toBe(true);
  });

  it("lists recent files only where they can be reopened, and examples from the catalog", () => {
    const recent = [{ name: "a.gspr", ref: "/a.gspr", at: 1 }, { name: "b.gspr", at: 2 }];
    const project = (over: Partial<MenuInputs>) => build(over)[0]!.items.map((i) => ("id" in i ? i.id : "-"));
    expect(project({ recent })).not.toContain("recent");
    const withRecent = build({ recent, canReopen: true })[0]!.items.find((i) => "id" in i && i.id === "recent") as {
      items: Array<{ label: string }>;
    };
    expect(withRecent.items.map((i) => i.label)).toEqual(["a.gspr"]); // b has no reopenable reference

    const examples = (cat: Partial<{ predefined: string[] }> = {}) =>
      (build({ catalog: { default: "default.csv", predefined: ["default.csv", "big.csv"], synthetic: [20, 40], ...cat } })[1]!.items.find(
        (i) => "id" in i && i.id === "example",
      ) as { items: Array<{ id: string; items?: Array<{ label: string }> }> }).items;
    const items = examples();
    expect(items.find((i) => i.id === "example-predefined")!.items!.map((i) => i.label)).toEqual(["big"]);
    expect(items.find((i) => i.id === "example-synthetic")!.items!.map((i) => i.label)).toEqual(["20 participants", "40 participants"]);
  });
});
