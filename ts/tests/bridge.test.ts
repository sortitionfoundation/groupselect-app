import { afterEach, describe, expect, it } from "vitest";
import type { AppStatus } from "../src/api/types";
import { GroupSelectApp } from "../src/state/app";
import { createBridge, type Bridge } from "./support/bridge";
import { fakeFiles } from "./support/files";

let bridge: Bridge | null = null;
afterEach(() => bridge?.dispose());

describe("the real engine behind the TS client", () => {
  it("boots, opens a project and serves views", async () => {
    bridge = createBridge();
    const app = new GroupSelectApp(bridge.client, fakeFiles());
    await bridge.client.ready;
    await app.mutate("project.new", {});
    const status = await app.views.load<AppStatus>("app.status");
    expect(status.status).toBe("open");
  });
});
