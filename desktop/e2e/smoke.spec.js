// Launches the real Electron app against the built bundle (../ts/dist) and drives it.
const path = require("node:path");
const { _electron: electron, expect, test } = require("@playwright/test");

const BOOT_BUDGET_MS = Number(process.env.BOOT_BUDGET_MS ?? 60_000);
const desktop = path.resolve(__dirname, "..");
// GS_EXECUTABLE: test the packaged app (as built by electron-builder) instead of the shell
// run from source. It must find its bundle in its own resources folder, so no GS_SITE_DIR.
const PACKAGED = process.env.GS_EXECUTABLE;

async function launch() {
  const args = PACKAGED ? [] : [path.join(desktop, "src", "main.cjs")];
  // CI runners lack the setuid sandbox helper Chromium wants on Linux.
  if (process.platform === "linux" && process.env.CI) args.push("--no-sandbox");
  const app = await electron.launch({
    ...(PACKAGED ? { executablePath: PACKAGED } : {}),
    args,
    env: PACKAGED
      ? { ...process.env, GS_SITE_DIR: "" }
      : { ...process.env, GS_SITE_DIR: path.resolve(desktop, "..", "ts", "dist") },
  });
  const page = await app.firstWindow();
  page.on("pageerror", (e) => console.error("[pageerror]", e.message));
  page.on("console", (m) => m.type() === "error" && console.error("[console.error]", m.text()));
  return { app, page };
}

/**
 * Stop the app without going through the window: closing a window with unsaved changes opens
 * a native "Discard your unsaved changes?" dialog (by design), which would wait for a human
 * forever and mask the real result of the test.
 */
async function shutdown(app) {
  await app.evaluate(({ app: electronApp }) => electronApp.exit(0)).catch(() => {});
  await app.close().catch(() => {});
}

const menu = async (page, name, ...rest) => {
  await page.getByRole("menuitem", { name, exact: true }).click();
  for (const label of rest) {
    await page.locator('[role="menuitem"] > span', { hasText: new RegExp(`^${label}$`) }).first().click();
  }
};

test("serves the bundle from app:// with the native bridge", async () => {
  const { app, page } = await launch();
  try {
    await expect(page.getByText("Split participants into discussion groups")).toBeVisible();
    expect(page.url()).toMatch(/^app:\/\/groupselect\//);
    const bridge = await page.evaluate(() => ({
      keys: Object.keys(window.sfElectron ?? {}).sort(),
      node: typeof window.require,
      process: typeof window.process,
    }));
    expect(await app.evaluate(({ app: electronApp }) => electronApp.isPackaged)).toBe(Boolean(PACKAGED));
    expect(bridge.keys).toEqual(["openFile", "platform", "quit", "saveFile"]);
    expect(bridge.node).toBe("undefined"); // no Node in the page
    expect(bridge.process).toBe("undefined");
  } finally {
    await shutdown(app);
  }
});

test("boots Pyodide offline-from-disk and loads an example dataset", async () => {
  const { app, page } = await launch();
  try {
    const t0 = Date.now();
    await page.getByRole("button", { name: "New project" }).click();
    await expect(page.getByRole("tab", { name: "Participants" })).toBeVisible({ timeout: BOOT_BUDGET_MS });
    console.log(`boot-to-interactive: ${Date.now() - t0} ms`);
    await menu(page, "Data", "Load example", "Synthetic dataset", "40 participants");
    const grid = page.getByRole("grid", { name: "Participants' data" });
    await expect(grid.getByText("Person 1", { exact: true })).toBeVisible();
  } finally {
    await shutdown(app);
  }
});

test("Project -> Quit closes the app", async () => {
  const { app, page } = await launch();
  await expect(page.getByText("Split participants into discussion groups")).toBeVisible();
  const closed = app.waitForEvent("close");
  await menu(page, "Project", "Quit");
  await closed;
});
