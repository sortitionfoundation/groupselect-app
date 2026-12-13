import { afterEach, describe, expect, it } from "vitest";
import { cleanup, fireEvent, screen, waitFor, within } from "@testing-library/svelte";
import { execFileSync } from "node:child_process";
import { mkdtempSync, readFileSync } from "node:fs";
import { tmpdir } from "node:os";
import { join } from "node:path";
import { get } from "svelte/store";
import type { FieldsUsage, GenerateSettings, ParticipantsTerms, ResultsTree } from "../src/api/types";
import { PYTHON } from "./support/bridge";
import { mountApp, stubLayout, type Mounted } from "./support/mount";

const version: string = JSON.parse(readFileSync(join(__dirname, "../package.json"), "utf8")).version;

let m: Mounted | null = null;
afterEach(() => {
  cleanup();
  m?.bridge.dispose();
  m = null;
});

/** A menu entry's accessible name also holds its shortcut: match on the label span. */
const menuItem = (label: string): HTMLButtonElement | undefined =>
  screen
    .queryAllByRole("menuitem")
    .find((el) => el.querySelector(":scope > span")?.textContent === label) as HTMLButtonElement | undefined;

const findMenuItem = (label: string) =>
  waitFor(() => {
    const el = menuItem(label);
    expect(el, `menu item "${label}"`).toBeTruthy();
    return el!;
  });

const menu = async (name: string, item: string) => {
  await fireEvent.click(screen.getByRole("menuitem", { name }));
  await fireEvent.click(await findMenuItem(item));
};

describe("project lifecycle", () => {
  it("shows the welcome page, then the tabs after New", async () => {
    m = await mountApp();
    expect(await screen.findByText("Split participants into discussion groups")).toBeTruthy();
    await fireEvent.click(screen.getByRole("button", { name: "New project" }));
    expect(await screen.findByRole("tab", { name: "Participants" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Generate" })).toBeTruthy();
    expect(screen.getByRole("tab", { name: "Results" })).toBeTruthy();
    expect(await screen.findByText(/No participants' data yet/)).toBeTruthy();
  });
});

async function newProjectWithExample(n = 20) {
  await m!.app.mutate("project.new", {});
  await m!.app.mutate("importing.loadExample", { kind: "synthetic", n });
}

describe("participants tab", () => {
  it("shows the imported data in a grid and an empty hint before", async () => {
    m = await mountApp();
    await newProjectWithExample();
    const grid = await screen.findByRole("grid", { name: "Participants' data" });
    expect(await within(grid).findByText("Person 1")).toBeTruthy();
    expect(within(grid).getAllByRole("columnheader").length).toBeGreaterThan(5);
    expect(screen.getByText(/· 20 participants/)).toBeTruthy();
  });

  it("renames a column from its header's context menu", async () => {
    m = await mountApp();
    await newProjectWithExample();
    const grid = await screen.findByRole("grid", { name: "Participants' data" });
    const header = (await within(grid).findAllByRole("columnheader"))[0]!;
    expect(header.textContent).toBe("Participant");
    await fireEvent.contextMenu(header);
    await fireEvent.click(await screen.findByRole("menuitem", { name: "Rename column…" }));
    const box = await screen.findByLabelText(/Column name/);
    await fireEvent.input(box, { target: { value: "Name" } });
    await fireEvent.click(within(screen.getByRole("dialog", { name: "Rename column" })).getByRole("button", { name: "Rename" }));
    await waitFor(() => expect(within(grid).getAllByRole("columnheader")[0]!.textContent).toBe("Name"));
  });

  it("edits the terms of a field", async () => {
    m = await mountApp();
    await newProjectWithExample();
    await fireEvent.click(await screen.findByRole("tab", { name: "Fields" }));
    await fireEvent.click(await screen.findByRole("option", { name: /Field A/ }));
    const input = await screen.findByLabelText("Term used for Feature A1");
    await fireEvent.input(input, { target: { value: "Group Alpha" } });
    await fireEvent.change(input, { target: { value: "Group Alpha" } });
    await waitFor(() => expect((screen.getByLabelText("Term used for Feature A1") as HTMLInputElement).value).toBe("Group Alpha"));
    // The engine really holds it (the view was rebuilt from Python).
    const terms = await m.app.views.load<ParticipantsTerms>("participants.terms", { field_id: 1 });
    expect(terms.terms.find((t) => t.found === "Feature A1")?.used).toBe("Group Alpha");
    await fireEvent.click(screen.getByRole("button", { name: "Reset terms" }));
    await waitFor(() => expect((screen.getByLabelText("Term used for Feature A1") as HTMLInputElement).value).toBe("Feature A1"));
  });
});

const openTab = async (name: string) => fireEvent.click(await screen.findByRole("tab", { name }));
const list = (name: string) => screen.getByRole("list", { name });
const itemsOf = (name: string) => within(list(name)).queryAllByRole("listitem").map((li) => li.textContent?.trim());

describe("generate tab", () => {
  it("moves fields with the keyboard and the context menu", async () => {
    m = await mountApp();
    await newProjectWithExample();
    await openTab("Generate");
    await screen.findByRole("list", { name: "Diversify:" });
    await waitFor(() => expect(itemsOf("Ignore and hide:").length).toBe(13));
    expect(itemsOf("Ignore and hide:").slice(0, 3)).toEqual(["Participant", "Field A", "Field B"]);

    // Alt+ArrowDown reorders within a list (engine round trip).
    const first = within(list("Ignore and hide:")).getAllByRole("listitem")[0]!;
    await fireEvent.keyDown(first, { key: "ArrowDown", altKey: true });
    await waitFor(() => expect(itemsOf("Ignore and hide:").slice(0, 3)).toEqual(["Field A", "Participant", "Field B"]));

    // Right-click -> "Move to" another list.
    const fieldA = within(list("Ignore and hide:")).getAllByRole("listitem")[0]!;
    await fireEvent.contextMenu(fieldA);
    await fireEvent.click(await screen.findByRole("menuitem", { name: 'Move to "Diversify"' }));
    await waitFor(() => expect(itemsOf("Diversify:")).toEqual(["Field A"]));
    expect(itemsOf("Ignore and hide:")).not.toContain("Field A");
    // The Diversify field gets a weight slider (HERMES is the default algorithm).
    expect(await screen.findByLabelText("Diversity weight of Field A")).toBeTruthy();
    // and the engine agrees
    const usage = await m.app.views.load<FieldsUsage>("fields.usage");
    expect(usage.modes.find((x) => x.mode === "Diversify")!.fields.map((f) => f.name)).toEqual(["Field A"]);
  });

  it("changes settings and recounts the groups", async () => {
    m = await mountApp();
    await newProjectWithExample(20);
    await openTab("Generate");
    const groups = await screen.findByTestId("n-groups");
    await waitFor(() => expect(groups.textContent?.trim()).toBe("3")); // ceil(20 / 8)
    const size = screen.getByLabelText("Group size");
    await fireEvent.input(size, { target: { value: "5" } });
    expect(groups.textContent?.trim()).toBe("4"); // live, before it is committed
    await fireEvent.change(size, { target: { value: "5" } });
    await waitFor(async () => {
      const v = await m!.app.views.load<GenerateSettings>("generate.settings");
      expect(v.settings.n_part_per_group).toBe(5);
      expect(v.nGroups).toBe(4);
    });
    // Nonsense falls back to the stored value.
    await fireEvent.input(size, { target: { value: "abc" } });
    await fireEvent.change(size, { target: { value: "abc" } });
    await waitFor(() => expect((size as HTMLInputElement).value).toBe("5"));
  });

  it("greys out advanced settings the algorithm does not use", async () => {
    m = await mountApp();
    await newProjectWithExample();
    await openTab("Generate");
    await fireEvent.change(await screen.findByLabelText("Algorithm"), { target: { value: "Legacy" } });
    await waitFor(() => expect(screen.queryByText("Diversity weights")).toBeNull());
    await fireEvent.click(screen.getByRole("button", { name: "Modify" }));
    const attempts = (await screen.findByText("Number of attempts:")).closest("label")!.querySelector("input")!;
    const swaps = screen.getByText("Swap rounds:").closest("label")!.querySelector("input")!;
    expect(attempts.disabled).toBe(false);
    expect(swaps.disabled).toBe(true);
    await fireEvent.input(attempts, { target: { value: "0" } });
    await fireEvent.click(screen.getByRole("button", { name: "OK" }));
    expect(await screen.findByText("Enter a whole number of 1 or more.")).toBeTruthy();
    await fireEvent.input(attempts, { target: { value: "7" } });
    await fireEvent.click(screen.getByRole("button", { name: "OK" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Advanced settings" })).toBeNull());
    const v = await m.app.views.load<GenerateSettings>("generate.settings");
    expect(v.settings.n_attempts).toBe(7);
  });

  it("adds and deletes a manual assignment", async () => {
    m = await mountApp();
    await newProjectWithExample();
    await openTab("Generate");
    await fireEvent.click(await screen.findByRole("button", { name: "Add" }));
    const dialog = await screen.findByRole("dialog", { name: "Add manual assignment" });
    const ok = within(dialog).getByRole("button", { name: "OK" }) as HTMLButtonElement;
    await waitFor(() => expect(ok.disabled).toBe(false));
    await fireEvent.click(ok);
    const manuals = screen.getByRole("listbox", { name: "Manual assignments" });
    const row = await within(manuals).findByRole("option", { name: /Group 1/ });
    expect(row.textContent).toMatch(/Group 1$/);
    await fireEvent.click(row);
    await fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    await waitFor(() => expect(within(manuals).queryByRole("option")).toBeNull());
  });
});

async function generate(rounds = 2) {
  const { app } = m!;
  await newProjectWithExample(20);
  await app.mutate("fields.move", { field_id: 1, mode: "Diversify" });
  await app.mutate("fields.move", { field_id: 2, mode: "Diversify" });
  await app.mutate("generate.setSettings", { changes: { n_allocations: rounds } });
  await openTab("Generate");
  await fireEvent.click(await screen.findByRole("button", { name: "Generate Groups!" }));
  const done = await screen.findByRole("dialog", { name: "Groups generated" }, { timeout: 20000 });
  expect(done.textContent).toMatch(/Diversity score: \d+(\.\d+)?%/);
  expect(done.textContent).toMatch(/Meeting score: \d+(\.\d+)?%/);
  await fireEvent.click(within(done).getByRole("button", { name: "OK" }));
}

describe("generating and results", () => {
  it("generates into a new setup, then into the same one", async () => {
    m = await mountApp();
    await generate(2);
    await openTab("Results");
    const tree = await screen.findByRole("tree", { name: "Setups and rounds" });
    expect(await within(tree).findByRole("button", { name: "Setup 1" })).toBeTruthy();
    expect(within(tree).getAllByRole("button").map((b) => b.textContent)).toEqual(["Setup 1", "Round 1", "Round 2"]);
    // Generating selected the new setup: its summary shows.
    expect(await screen.findByRole("table", { name: "Setup summary" })).toBeTruthy();

    // Generate again into the existing setup.
    await openTab("Generate");
    await fireEvent.change(screen.getByLabelText("Target setup"), { target: { value: String((await m.app.views.load<any>("results.tree")).setups[0].setup_id) } });
    await fireEvent.click(screen.getByRole("button", { name: "Generate Groups!" }));
    const done = await screen.findByRole("dialog", { name: "Groups generated" }, { timeout: 20000 });
    await fireEvent.click(within(done).getByRole("button", { name: "OK" }));
    const t = await m.app.views.load<ResultsTree>("results.tree");
    expect(t.setups.length).toBe(1);
    expect(t.setups[0]!.allocations.length).toBe(4);
  }, 60000);

  it("shows a round, moves a participant by dragging, and renames/deletes", async () => {
    m = await mountApp();
    await generate(1);
    await openTab("Results");
    const tree = await screen.findByRole("tree", { name: "Setups and rounds" });
    await fireEvent.click(await within(tree).findByRole("button", { name: "Round 1" }));
    const g1 = await screen.findByRole("list", { name: "Group 1" }, { timeout: 5000 }).catch(() => null);
    expect(g1).toBeNull(); // DragLists in the grid have no title: they are found by their group
    const lists = await waitFor(() => {
      const found = document.querySelectorAll("ul[data-draglist^='g']");
      expect(found.length).toBeGreaterThan(1);
      return [...found] as HTMLElement[];
    });
    const sizes = () => [...document.querySelectorAll("ul[data-draglist^='g']")].map((ul) => ul.querySelectorAll(":scope > li.item").length);
    const before = sizes();
    expect(before.reduce((a, b) => a + b, 0)).toBe(20);
    const firstOfGroup1 = lists[0]!.querySelector("li.item")!;
    const label = firstOfGroup1.textContent!.trim();

    const restore = stubLayout();
    try {
      await fireEvent.pointerDown(firstOfGroup1, { clientX: 10, clientY: 10, button: 0, pointerId: 1 });
      await fireEvent.pointerMove(firstOfGroup1, { clientX: 14, clientY: 12, pointerId: 1 });
      await fireEvent.pointerMove(firstOfGroup1, { clientX: 210, clientY: 1000, pointerId: 1 }); // below group 2's rows
      await fireEvent.pointerUp(firstOfGroup1, { clientX: 210, clientY: 1000, pointerId: 1 });
    } finally {
      restore();
    }
    // Dropped below the last row of group 2 -> appended there.
    await waitFor(() => expect(sizes().slice(0, 2)).toEqual([before[0]! - 1, before[1]! + 1]));
    await waitFor(() => {
      const second = [...document.querySelectorAll("ul[data-draglist='g1'] > li.item")].map((li) => li.textContent!.trim());
      expect(second[second.length - 1]).toBe(label);
    });
    // And the engine holds it (the stats came from Python, not from the overlay).
    const grid = await m.app.views.load<any>("results.grid", {
      setup_id: (await m.app.views.load<any>("results.tree")).setups[0].setup_id,
      allocation_id: (await m.app.views.load<any>("results.tree")).setups[0].allocations[0].allocation_id,
    });
    expect(grid.groups[1].size).toBe(before[1]! + 1);
    expect(await m.app.views.load<any>("app.status")).toMatchObject({ dirty: true });

    // Rename the round through the context menu.
    await fireEvent.contextMenu(within(tree).getByRole("button", { name: "Round 1" }));
    await fireEvent.click(await screen.findByRole("menuitem", { name: "Rename" }));
    const box = await screen.findByLabelText("Name:");
    await fireEvent.input(box, { target: { value: "Morning" } });
    await fireEvent.click(within(screen.getByRole("dialog", { name: "Rename" })).getByRole("button", { name: "Rename" }));
    expect(await within(tree).findByRole("button", { name: "Morning" })).toBeTruthy();

    // Delete it (confirm first).
    await fireEvent.click(screen.getByRole("button", { name: "Delete" }));
    const confirm = await screen.findByRole("dialog", { name: "Confirm delete" });
    expect(confirm.textContent).toMatch(/Delete round "Morning"\?/);
    await fireEvent.click(within(confirm).getByRole("button", { name: "Delete" }));
    await waitFor(() => expect(within(tree).queryByRole("button", { name: "Morning" })).toBeNull());
    expect(within(tree).getByRole("button", { name: "Setup 1" })).toBeTruthy();
  }, 60000);
});

const text = (b: Uint8Array) => new TextDecoder().decode(b);

describe("export", () => {
  it("exports XLSX with the defaults, then CSV, then repeats the last export", async () => {
    m = await mountApp();
    await generate(2);
    const { backend } = m;

    await menu("Data", "Export as…");
    const dialog = await screen.findByRole("dialog", { name: "Export as…" });
    const xlsx = within(dialog).getByRole("radio", { name: /Excel workbook/ }) as HTMLInputElement;
    expect(xlsx.checked).toBe(true);
    // Everything is checked by default; "All" is on.
    const all = within(dialog).getByRole("checkbox", { name: "All" }) as HTMLInputElement;
    expect(all.checked).toBe(true);
    // Unchecking one round leaves "All" and its setup partially checked.
    await fireEvent.click(within(dialog).getByRole("checkbox", { name: "Round 2" }));
    expect(all.indeterminate).toBe(true);
    expect((within(dialog).getByRole("checkbox", { name: "Setup 1" }) as HTMLInputElement).indeterminate).toBe(true);
    await fireEvent.click(within(dialog).getByRole("checkbox", { name: "Round 2" }));
    expect(all.indeterminate).toBe(false);
    await fireEvent.click(within(dialog).getByRole("button", { name: "OK" }));
    await waitFor(() => expect(backend.saved.length).toBe(1));
    const file = backend.saved[0]!;
    expect(file.name).toMatch(/ - GroupSelect\.xlsx$/);
    expect(text(file.bytes.slice(0, 2))).toBe("PK"); // a zip: a real workbook
    expect(file.mime).toContain("spreadsheetml");
    expect(file.saveAs).toBe(true);

    // CSV: a single component, "All" cannot be chosen.
    await menu("Data", "Export as…");
    const d2 = await screen.findByRole("dialog", { name: "Export as…" });
    // It reopens with the previous settings.
    expect((within(d2).getByRole("radio", { name: /Excel workbook/ }) as HTMLInputElement).checked).toBe(true);
    await fireEvent.click(within(d2).getByRole("radio", { name: /CSV file/ }));
    expect((within(d2).getByRole("button", { name: "All" }) as HTMLButtonElement).disabled).toBe(true);
    // The first round is selected by default; the summary is available too.
    await fireEvent.click(within(d2).getByRole("button", { name: "Raw participant data" }));
    await fireEvent.click(within(d2).getByRole("button", { name: "OK" }));
    await waitFor(() => expect(backend.saved.length).toBe(2));
    const csv = backend.saved[1]!;
    expect(csv.name).toMatch(/\.csv$/);
    expect(text(csv.bytes).split("\n")[0]).toContain("Participant");
    expect(text(csv.bytes)).toContain("Person 1");

    // "Export" repeats the last one.
    await menu("Data", "Export");
    await waitFor(() => expect(backend.saved.length).toBe(3));
    expect(backend.saved[2]!.name).toMatch(/\.csv$/);
    expect(text(backend.saved[2]!.bytes)).toBe(text(csv.bytes));
  }, 60000);

  it("cannot export before there is data, and 'Export' needs a first export", async () => {
    m = await mountApp();
    await m.app.mutate("project.new", {});
    await screen.findByRole("tab", { name: "Results" });
    await fireEvent.click(screen.getByRole("menuitem", { name: "Data" }));
    await waitFor(() => expect(menuItem("Export as…")).toBeTruthy());
    expect(menuItem("Export as…")!.disabled).toBe(true);
    expect(menuItem("Export")!.disabled).toBe(true);
    // (the menu stays open; it re-renders when the data arrives)
    await newProjectWithExample();
    await waitFor(() => expect(menuItem("Export as…")!.disabled).toBe(false));
    expect(menuItem("Export")!.disabled).toBe(true);
  });
});

describe("saving and opening", () => {
  it("saves, keeps unsaved changes honest, and opens the file again", async () => {
    m = await mountApp();
    await generate(1);
    const { backend, app } = m;
    expect((await app.views.load<any>("app.status")).dirty).toBe(true);

    // A cancelled picker is not a save.
    backend.allowSave = false;
    await menu("Project", "Save");
    await new Promise((r) => setTimeout(r, 200));
    expect((await app.views.load<any>("app.status")).dirty).toBe(true);
    backend.allowSave = true;

    await menu("Project", "Save");
    await waitFor(async () => expect((await app.views.load<any>("app.status")).dirty).toBe(false));
    expect(backend.saved.at(-1)!.name).toBe("Untitled.gspr");
    expect((await app.views.load<any>("app.status")).file_name).toBe("Untitled.gspr");
    expect(document.title).toBe("Untitled.gspr — GroupSelect");
    const bytes = backend.saved.at(-1)!.bytes;

    // Close: no prompt when clean; the welcome page returns.
    await menu("Project", "Close");
    expect(await screen.findByText("Split participants into discussion groups")).toBeTruthy();

    // Open it again.
    backend.nextOpen = { name: "event.gspr", bytes };
    await menu("Project", "Open…");
    const tree = await screen.findByRole("tree", { name: "Setups and rounds" }, { timeout: 5000 }).catch(() => null);
    expect(tree).toBeNull(); // opens on the Participants tab
    await openTab("Results");
    const t = await screen.findByRole("tree", { name: "Setups and rounds" });
    expect(await within(t).findByRole("button", { name: "Round 1" })).toBeTruthy();
    expect((await app.views.load<any>("app.status"))).toMatchObject({ file_name: "event.gspr", dirty: false });
  }, 60000);

  it("asks before throwing unsaved work away, with a Save option", async () => {
    m = await mountApp();
    await newProjectWithExample();
    const { backend } = m;
    await menu("Project", "Close");
    const prompt = await screen.findByRole("dialog", { name: "Unsaved changes" });
    await fireEvent.click(within(prompt).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Unsaved changes" })).toBeNull());
    expect(screen.queryByText("Split participants into discussion groups")).toBeNull();

    await menu("Project", "Close");
    await fireEvent.click(within(await screen.findByRole("dialog", { name: "Unsaved changes" })).getByRole("button", { name: "Save" }));
    await waitFor(() => expect(backend.saved.length).toBe(1));
    expect(await screen.findByText("Split participants into discussion groups")).toBeTruthy();
  });

  it("Quit also checks for unsaved changes", async () => {
    m = await mountApp();
    await newProjectWithExample();
    await menu("Project", "Quit");
    const prompt = await screen.findByRole("dialog", { name: "Unsaved changes" });
    await fireEvent.click(within(prompt).getByRole("button", { name: "Discard" }));
    await waitFor(() => expect(m!.files.quits).toBe(1));
  });
});

const csvFile = (name = "people.csv") => ({
  name,
  bytes: new TextEncoder().encode(
    "Name;Gender;Age\n" +
      Array.from({ length: 12 }, (_, i) => `Person ${i + 1};${i % 2 ? "F" : "M"};${30 + i}`).join("\n") +
      "\n",
  ),
});

describe("importing", () => {
  it("previews a CSV, auto-detects headings, drops a column and imports", async () => {
    m = await mountApp();
    await m.app.mutate("project.new", {});
    m.backend.nextOpen = csvFile();
    await menu("Data", "Import file…");
    const dialog = await screen.findByRole("dialog", { name: "Import people.csv" });
    // The preview is the whole sheet, numbered like a spreadsheet.
    const grid = await within(dialog).findByRole("grid", { name: "File preview" });
    expect(await within(grid).findByText("Person 3")).toBeTruthy();
    expect(within(grid).getByText("Name")).toBeTruthy(); // row 1 is data until told otherwise

    const first = within(dialog).getByLabelText("First data row") as HTMLInputElement;
    const last = within(dialog).getByLabelText("Last data row") as HTMLInputElement;
    expect(first.value).toBe("2");
    expect(last.value).toBe("13");
    expect(within(dialog).getByText(/12 participants \(rows 2–13\), 3 of 3 columns/)).toBeTruthy();

    await fireEvent.click(within(dialog).getByRole("button", { name: "Auto-detect headings" }));
    await waitFor(() => expect((within(dialog).getByLabelText("Name of column B") as HTMLInputElement).value).toBe("Gender"));
    expect((within(dialog).getByLabelText("Name of column A") as HTMLInputElement).value).toBe("Name");

    // Skip the age column and the last row.
    await fireEvent.click(within(dialog).getByLabelText("Import column C"));
    await fireEvent.change(last, { target: { value: "12" } });
    expect(await within(dialog).findByText(/11 participants \(rows 2–12\), 2 of 3 columns/)).toBeTruthy();
    await fireEvent.click(within(dialog).getByRole("button", { name: "OK" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Import people.csv" })).toBeNull());

    const gridData = await screen.findByRole("grid", { name: "Participants' data" });
    expect(await within(gridData).findByText("Person 11")).toBeTruthy();
    expect(within(gridData).queryByText("Person 12")).toBeNull();
    expect(within(gridData).getAllByRole("columnheader").map((h) => h.textContent)).toEqual(["Name", "Gender"]);
    // A toast tells what happened.
    expect(await screen.findByText("Imported 11 participants.")).toBeTruthy();
  });

  it("offers separator and quote for CSV and re-parses when they change", async () => {
    m = await mountApp();
    await m.app.mutate("project.new", {});
    m.backend.nextOpen = csvFile();
    await menu("Data", "Import file…");
    const dialog = await screen.findByRole("dialog", { name: "Import people.csv" });
    const grid = await within(dialog).findByRole("grid", { name: "File preview" });
    await within(grid).findByText("Person 3");
    expect(within(dialog).getAllByRole("checkbox").length).toBe(3);
    // With a comma separator the whole line is one column.
    const sep = within(dialog).getByText("Separator").closest("label")!.querySelector("select")!;
    const comma = [...sep.options].find((o) => o.textContent!.toLowerCase().includes("comma"))!;
    await fireEvent.change(sep, { target: { value: comma.value } });
    await waitFor(() => expect(within(dialog).getAllByRole("checkbox").length).toBe(1));
    await fireEvent.click(within(dialog).getByRole("button", { name: "Cancel" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
    expect((await m.app.views.load<any>("participants.meta")).hasData).toBe(false);
  });

  it("explains a file that cannot be read", async () => {
    m = await mountApp();
    await m.app.mutate("project.new", {});
    m.backend.nextOpen = { name: "notes.txt", bytes: new TextEncoder().encode("hello") };
    await menu("Data", "Import file…");
    const err = await screen.findByRole("dialog", { name: "Could not read the file" });
    expect(err.textContent).toMatch(/\S/);
    expect(screen.queryByRole("dialog", { name: /Import/ })).toBeNull();
  });

  it("loads examples from the menu and updates the import", async () => {
    m = await mountApp();
    await m.app.mutate("project.new", {});
    await waitFor(() => expect(get(m!.app.catalog)).not.toBeNull());
    await fireEvent.click(screen.getByRole("menuitem", { name: "Data" }));
    await fireEvent.click(await findMenuItem("Load example"));
    await fireEvent.click(await findMenuItem("Synthetic dataset"));
    await fireEvent.click(await findMenuItem("40 participants"));
    await waitFor(async () => expect((await m!.app.views.load<any>("participants.meta")).nRows).toBe(40));

    // Results refer to participants by position: reimporting different data drops them.
    await m.app.mutate("fields.move", { field_id: 1, mode: "Diversify" });
    await m.app.mutate("allocation.run", { setup_id: null });
    expect((await m.app.views.load<any>("results.tree")).setups.length).toBe(1);
    await menu("Data", "Update import");
    await waitFor(async () => expect((await m!.app.views.load<any>("results.tree")).setups.length).toBe(1)); // same size: kept
  }, 60000);
});

describe("help", () => {
  it("opens About, with the version, even without a project", async () => {
    m = await mountApp();
    await menu("Help", "About");
    const about = await screen.findByRole("dialog", { name: "About GroupSelect" });
    await waitFor(() => expect(about.textContent).toContain(`Version: ${version}`));
    await fireEvent.click(within(about).getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).toBeNull());
  });
});

describe("cancelling a run", () => {
  it("terminates the engine, reloads the project, and everything keeps working", async () => {
    m = await mountApp();
    const { app, bridge } = m;
    await newProjectWithExample(20);
    await app.mutate("fields.move", { field_id: 1, mode: "Diversify" });
    await app.mutate("generate.setSettings", { changes: { algorithm: "Legacy", n_attempts: 2000000 } });
    await menu("Project", "Save");
    await waitFor(async () => expect((await app.views.load<any>("app.status")).file_name).toBe("Untitled.gspr"));
    await app.mutate("generate.setSettings", { changes: { n_allocations: 2 } }); // dirty again

    await openTab("Generate");
    await fireEvent.click(await screen.findByRole("button", { name: "Generate Groups!" }));
    const overlay = await screen.findByRole("dialog", { name: "Generating groups" });
    expect(bridge.transports.length).toBe(1);
    await fireEvent.click(within(overlay).getByRole("button", { name: "Cancel" }));
    expect(await screen.findByText("Generation cancelled. Nothing was changed.")).toBeTruthy();
    await waitFor(() => expect(bridge.transports.length).toBe(2), { timeout: 15000 }); // a fresh engine
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Generating groups" })).toBeNull());

    // The project came back from the snapshot: same data, same settings, still unsaved, same name.
    await waitFor(async () => {
      const status = await app.views.load<any>("app.status");
      expect(status).toMatchObject({ status: "open", dirty: true, file_name: "Untitled.gspr" });
    }, { timeout: 15000 });
    const settings = await app.views.load<any>("generate.settings");
    expect(settings.settings).toMatchObject({ algorithm: "Legacy", n_attempts: 2000000, n_allocations: 2 });
    expect(settings.nParticipants).toBe(20);
    expect((await app.views.load<any>("results.tree")).setups).toEqual([]);

    // The new engine counts revisions from scratch: edits must not be refused as stale.
    const rounds = await screen.findByLabelText("Number of rounds");
    await fireEvent.input(rounds, { target: { value: "3" } });
    await fireEvent.change(rounds, { target: { value: "3" } });
    await waitFor(async () => expect((await app.views.load<any>("generate.settings")).settings.n_allocations).toBe(3), {
      timeout: 10000,
    });
    expect(screen.queryByRole("dialog", { name: /went wrong|error/i })).toBeNull();

    // And it can generate for real afterwards.
    await app.mutate("generate.setSettings", { changes: { n_attempts: 20, n_allocations: 1 } });
    await fireEvent.click(screen.getByRole("button", { name: "Generate Groups!" }));
    const done = await screen.findByRole("dialog", { name: "Groups generated" }, { timeout: 20000 });
    await fireEvent.click(within(done).getByRole("button", { name: "OK" }));
    expect((await app.views.load<any>("results.tree")).setups.length).toBe(1);
  }, 60000);
});

describe("importing a workbook", () => {
  it("offers the sheets and previews the one picked", async () => {
    const dir = mkdtempSync(join(tmpdir(), "gs-"));
    const path = join(dir, "event.xlsx");
    execFileSync(
      PYTHON,
      [
        "-c",
        `
import sys, openpyxl
wb = openpyxl.Workbook()
a = wb.active; a.title = "Invitees"
a.append(["Name", "Gender"]); a.append(["Ann", "F"]); a.append(["Bob", "M"]); a.append(["Cy", "M"])
b = wb.create_sheet("Reserve")
b.append(["Who", "Region", "Age"]); b.append(["Di", "North", "40"]); b.append(["Ed", "South", "41"])
wb.save(sys.argv[1])
`,
        path,
      ],
    );
    m = await mountApp();
    await m.app.mutate("project.new", {});
    m.backend.nextOpen = { name: "event.xlsx", bytes: new Uint8Array(readFileSync(path)) };
    await menu("Data", "Import file…");
    const dialog = await screen.findByRole("dialog", { name: "Import event.xlsx" });
    const grid = await within(dialog).findByRole("grid", { name: "File preview" });
    expect(await within(grid).findByText("Ann")).toBeTruthy();
    const sheet = within(dialog).getByText("Sheet").closest("label")!.querySelector("select")!;
    expect([...sheet.options].map((o) => o.textContent)).toEqual(["Invitees", "Reserve"]);
    expect(within(dialog).queryByText("Separator")).toBeNull(); // CSV-only

    await fireEvent.change(sheet, { target: { value: "1" } });
    expect(await within(grid).findByText("Region")).toBeTruthy();
    expect(within(dialog).getAllByRole("checkbox").length).toBe(3);
    expect((within(dialog).getByLabelText("Last data row") as HTMLInputElement).value).toBe("3");
    await fireEvent.click(within(dialog).getByRole("button", { name: "Auto-detect headings" }));
    await waitFor(() => expect((within(dialog).getByLabelText("Name of column B") as HTMLInputElement).value).toBe("Region"));
    await fireEvent.click(within(dialog).getByRole("button", { name: "OK" }));
    await waitFor(() => expect(screen.queryByRole("dialog", { name: "Import event.xlsx" })).toBeNull());
    const meta = await m.app.views.load<any>("participants.meta");
    expect(meta).toMatchObject({ nRows: 2, kind: "file" });
    expect(meta.columns.map((c: any) => c.name)).toEqual(["Who", "Region", "Age"]);

    // "Update import" asks for the file again and re-reads it.
    m.backend.nextOpen = { name: "event.xlsx", bytes: new Uint8Array(readFileSync(path)) };
    await menu("Data", "Update import");
    await waitFor(() => expect(m!.backend.opens.length).toBe(2));
    await waitFor(async () => expect((await m!.app.views.load<any>("app.status")).rev).toBeGreaterThan(meta.rev));
  }, 60000);
});

describe("moving a participant without dragging", () => {
  it("offers 'Move to Group N' from the context menu and the keyboard", async () => {
    m = await mountApp();
    await generate(1);
    await openTab("Results");
    const tree = await screen.findByRole("tree", { name: "Setups and rounds" });
    await fireEvent.click(await within(tree).findByRole("button", { name: "Round 1" }));
    const lists = await waitFor(() => {
      const found = document.querySelectorAll("ul[data-draglist^='g']");
      expect(found.length).toBe(3);
      return [...found] as HTMLElement[];
    });
    const sizes = () => [...document.querySelectorAll("ul[data-draglist^='g']")].map((ul) => ul.querySelectorAll(":scope > li.item").length);
    const before = sizes();
    const who = lists[0]!.querySelector("li.item")!;
    const label = who.textContent!.trim();

    await fireEvent.contextMenu(who);
    const menuEl = await screen.findByRole("menu");
    expect(within(menuEl).getAllByRole("menuitem").map((i) => i.textContent)).toEqual(["Move to Group 2", "Move to Group 3"]);
    await fireEvent.click(within(menuEl).getByRole("menuitem", { name: "Move to Group 3" }));
    await waitFor(() => expect(sizes()).toEqual([before[0]! - 1, before[1]!, before[2]! + 1]));
    const third = [...document.querySelectorAll("ul[data-draglist='g2'] > li.item")].map((li) => li.textContent!.trim());
    expect(third.at(-1)).toBe(label);

    // Enter on a focused participant opens the same menu.
    const other = document.querySelector("ul[data-draglist='g1'] > li.item")!;
    await fireEvent.keyDown(other, { key: "Enter" });
    expect(await screen.findByRole("menu")).toBeTruthy();
    await fireEvent.keyDown(document.body, { key: "Escape" });
    await waitFor(() => expect(screen.queryByRole("menu")).toBeNull());
  }, 60000);
});
