/** The menu bar: `GSMainWindow._define_menu()` plus base-app's Project/Help menus. */
import type { MenuItem, MenuSpec, RecentEntry } from "@sf/base-app";
import type { ExampleCatalog } from "./api/types";
import type { GroupSelectApp } from "./state/app";

export interface MenuInputs {
  recent: RecentEntry[];
  canReopen: boolean;
  catalog: ExampleCatalog | null;
  hasData: boolean;
  canRepeatExport: boolean;
}

/** The file name without its extension. */
const predefinedLabel = (name: string): string => name.replace(/\.csv$/i, "");

function exampleMenu(app: GroupSelectApp, catalog: ExampleCatalog | null): MenuItem {
  const items: MenuItem[] = [
    {
      type: "action",
      id: "example-default",
      label: "Default example",
      description: "Load the default example dataset bundled with groupselect.",
      onSelect: () => app.loadExample("default"),
    },
  ];
  if (catalog) {
    // The default example has its own entry above.
    const predefined = catalog.predefined.filter((n) => n !== catalog.default);
    items.push({ type: "separator" });
    items.push({
      type: "submenu",
      id: "example-predefined",
      label: "Predefined datasets",
      disabled: predefined.length === 0,
      items: predefined.map(
        (name): MenuItem => ({
          type: "action",
          id: `example-predefined-${name}`,
          label: predefinedLabel(name),
          description: `Load the '${predefinedLabel(name)}' example dataset.`,
          onSelect: () => app.loadExample("predefined", name),
        }),
      ),
    });
    items.push({
      type: "submenu",
      id: "example-synthetic",
      label: "Synthetic dataset",
      items: catalog.synthetic.map(
        (n): MenuItem => ({
          type: "action",
          id: `example-synthetic-${n}`,
          label: `${n} participants`,
          description: `Generate a random synthetic example dataset with ${n} participants.`,
          onSelect: () => app.loadExample("synthetic", n),
        }),
      ),
    });
  }
  return {
    type: "submenu",
    id: "example",
    label: "Load example",
    items,
  };
}

export function buildMenus(app: GroupSelectApp, m: MenuInputs): MenuSpec[] {
  const recent: MenuItem[] = m.recent
    .filter((r) => r.ref)
    .map((r) => ({
      type: "action" as const,
      id: `recent-${r.ref}`,
      label: r.name,
      whenClosed: true,
      onSelect: () => app.openRecent(r.ref!),
    }));
  const project: MenuItem[] = [
    {
      type: "action",
      id: "new",
      label: "New",
      shortcut: "Ctrl+N",
      description: "Create new project",
      whenClosed: true,
      onSelect: () => app.newProject(),
    },
    {
      type: "action",
      id: "open",
      label: "Open…",
      shortcut: "Ctrl+O",
      description: "Open existing project",
      whenClosed: true,
      onSelect: () => app.openProject(),
    },
    ...(m.canReopen
      ? [
          {
            type: "submenu" as const,
            id: "recent",
            label: "Open recent",
            whenClosed: true,
            disabled: recent.length === 0,
            items: recent,
          },
        ]
      : []),
    { type: "separator" },
    {
      type: "action",
      id: "save",
      label: "Save",
      shortcut: "Ctrl+S",
      description: "Save project",
      onSelect: () => void app.saveProject(),
    },
    {
      type: "action",
      id: "save-as",
      label: "Save as…",
      shortcut: "Ctrl+Shift+S",
      description: "Save project as",
      onSelect: () => void app.saveProject(true),
    },
    { type: "separator" },
    {
      type: "action",
      id: "close",
      label: "Close",
      shortcut: "Ctrl+W",
      description: "Close project",
      onSelect: () => app.closeProject(),
    },
    {
      type: "action",
      id: "quit",
      label: "Quit",
      shortcut: "Ctrl+Q",
      description: "Quit application",
      whenClosed: true,
      onSelect: () => app.quit(),
    },
  ];
  const data: MenuItem[] = [
    {
      type: "action",
      id: "import",
      label: "Import file…",
      shortcut: "Ctrl+I",
      description: "Import people data from a file saved on this device.",
      onSelect: () => app.importFile(),
    },
    {
      type: "action",
      id: "update",
      label: "Update import",
      shortcut: "Shift+F5",
      description: "Update imported data from the previously imported source.",
      disabled: !m.hasData,
      onSelect: () => app.updateImport(),
    },
    { type: "separator" },
    exampleMenu(app, m.catalog),
    { type: "separator" },
    {
      type: "action",
      id: "export-as",
      label: "Export as…",
      shortcut: "Ctrl+E",
      description: "Choose what to export, then export participants' data and/or results to a file.",
      disabled: !m.hasData,
      onSelect: () => app.exportAs(),
    },
    {
      type: "action",
      id: "export",
      label: "Export",
      shortcut: "Ctrl+Shift+E",
      description: "Repeat the last successful export.",
      disabled: !m.canRepeatExport,
      onSelect: () => app.exportRepeat(),
    },
  ];
  return [
    { id: "project", label: "Project", items: project },
    { id: "data", label: "Data", items: data },
    {
      id: "help",
      label: "Help",
      items: [
        {
          type: "action",
          id: "about",
          label: "About",
          description: "Details about this software.",
          whenClosed: true,
          onSelect: () => app.modal.set({ kind: "about" }),
        },
      ],
    },
  ];
}
