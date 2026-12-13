import { expect, test, type Page } from "@playwright/test";
import { SITE } from "./site";

/** Budget for a cold boot (Pyodide + numpy + pandas + our wheels + warm-up). */
const BOOT_BUDGET_MS = Number(process.env.BOOT_BUDGET_MS ?? 120_000);

test.beforeEach(async ({ page }) => {
  // Force the plain anchor-download path: a native save picker cannot be driven headless.
  await page.addInitScript(() => {
    delete (window as unknown as Record<string, unknown>).showSaveFilePicker;
  });
  page.on("pageerror", (e) => console.error("[pageerror]", e.message));
  page.on("console", (m) => {
    if (m.type() === "error") console.error("[console.error]", m.text());
  });
});

const menu = async (page: Page, name: string, ...path: string[]) => {
  await page.getByRole("menuitem", { name, exact: true }).click();
  for (const label of path) {
    // An entry's accessible name also carries its shortcut: match on the label span.
    await page.locator('[role="menuitem"] > span', { hasText: new RegExp(`^${label}$`) }).first().click();
  }
};

async function bootWithExample(page: Page) {
  const t0 = Date.now();
  await page.goto("./");
  await expect(page.getByText("Split participants into discussion groups")).toBeVisible();
  await page.getByRole("button", { name: "New project" }).click();
  // The tabs only appear once the engine answered `project.new`, i.e. after a full boot.
  await expect(page.getByRole("tab", { name: "Participants" })).toBeVisible({ timeout: BOOT_BUDGET_MS });
  const bootMs = Date.now() - t0;
  console.log(`boot-to-interactive: ${bootMs} ms`);
  expect(bootMs, "cold boot over budget").toBeLessThan(BOOT_BUDGET_MS);

  await menu(page, "Data", "Load example", "Synthetic dataset", "40 participants");
  const grid = page.getByRole("grid", { name: "Participants' data" });
  await expect(grid.getByText("Person 1", { exact: true })).toBeVisible();
}

test("boots Pyodide and loads an example dataset", async ({ page }) => {
  await bootWithExample(page);
  await expect(page.getByText(/· 40 participants/)).toBeVisible();
});

test("generates groups and shows them in the Results tab", async ({ page }) => {
  await bootWithExample(page);
  await page.getByRole("tab", { name: "Generate" }).click();
  await page.getByRole("button", { name: "Generate Groups!" }).click();
  const done = page.getByRole("dialog", { name: "Groups generated" });
  await expect(done).toBeVisible({ timeout: 120_000 });
  await expect(done).toContainText(/Diversity score: \d+(\.\d+)?%/);
  await done.getByRole("button", { name: "OK" }).click();

  await page.getByRole("tab", { name: "Results" }).click();
  const tree = page.getByRole("tree", { name: "Setups and rounds" });
  await expect(tree.getByRole("button", { name: "Setup 1" })).toBeVisible();
});

test("exports an Excel workbook (needs the vendored openpyxl)", async ({ page }) => {
  await bootWithExample(page);
  await menu(page, "Data", "Export as…");
  const dialog = page.getByRole("dialog", { name: "Export as…" });
  const download = page.waitForEvent("download");
  await dialog.getByRole("button", { name: "OK" }).click();
  const file = await (await download).createReadStream();
  const head: Buffer = await new Promise((resolve, reject) => {
    file.once("data", resolve);
    file.once("error", reject);
  });
  expect(head.subarray(0, 2).toString("latin1")).toBe("PK"); // a zip: a real .xlsx
});

test("serves the runtime from its own origin only", async ({ page }) => {
  const foreign: string[] = [];
  const own = new URL(SITE).origin;
  page.on("request", (r) => {
    const u = new URL(r.url());
    if (u.protocol.startsWith("http") && u.origin !== own) foreign.push(r.url());
  });
  await bootWithExample(page);
  expect(foreign, "requests to third-party origins").toEqual([]);
});
