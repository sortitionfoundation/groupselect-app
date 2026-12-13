import { readFileSync } from "node:fs";
import { resolve } from "node:path";
import { describe, expect, it } from "vitest";
import { apiDrift, describeDrift, hasDrift } from "@sf/base-app";
import { apiKeys, viewKeys } from "../src/api/methods";

describe("API drift", () => {
  it("the TypeScript Api matches the committed schema/api.json", () => {
    const schema = JSON.parse(readFileSync(resolve(__dirname, "../../schema/api.json"), "utf8"));
    const drift = apiDrift({ methods: Object.keys(apiKeys), views: Object.keys(viewKeys) }, schema);
    expect(hasDrift(drift), describeDrift(drift)).toBe(false);
  });
});
