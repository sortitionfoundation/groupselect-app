import { svelte } from "@sveltejs/vite-plugin-svelte";
import { defineConfig } from "vite";

export default defineConfig({
  plugins: [svelte()],
  // Relative asset URLs: served from the domain root, a Pages subpath or an Electron protocol.
  base: "./",
  // `@sf/base-app` is linked from a sibling checkout: one copy of Svelte only.
  resolve: { dedupe: ["svelte"] },
  worker: { format: "es" },
  server: { fs: { allow: ["..", "../../base-app"] } },
  build: { target: "es2022" },
});
