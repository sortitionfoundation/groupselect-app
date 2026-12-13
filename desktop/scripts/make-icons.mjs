#!/usr/bin/env node
/**
 * Render the app icon and the Microsoft Store tile assets from `assets/logo.svg` into `build/`
 * (git-ignored; electron-builder's `buildResources`). Runs in CI before `electron-builder`.
 *
 *   build/icon.png                         1024x1024, electron-builder derives .ico/.icns from it
 *   build/appx/StoreLogo.png               50x50
 *   build/appx/Square44x44Logo.png         44x44
 *   build/appx/Square150x150Logo.png       150x150
 *   build/appx/Wide310x150Logo.png         310x150, logo centred on transparent
 */
import { mkdirSync, readFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import sharp from "sharp";

const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
const svg = readFileSync(join(root, "assets", "logo.svg"));
mkdirSync(join(root, "build", "appx"), { recursive: true });

const square = (size) => sharp(svg, { density: 384 }).resize(size, size, { fit: "contain", background: { r: 0, g: 0, b: 0, alpha: 0 } });

await square(1024).png().toFile(join(root, "build", "icon.png"));
for (const [name, size] of [["StoreLogo", 50], ["Square44x44Logo", 44], ["Square150x150Logo", 150]]) {
  await square(size).png().toFile(join(root, "build", "appx", `${name}.png`));
}
await sharp({ create: { width: 310, height: 150, channels: 4, background: { r: 0, g: 0, b: 0, alpha: 0 } } })
  .composite([{ input: await square(150).png().toBuffer(), gravity: "center" }])
  .png()
  .toFile(join(root, "build", "appx", "Wide310x150Logo.png"));
console.log("Icons written to build/");
