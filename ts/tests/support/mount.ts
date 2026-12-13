import { render } from "@testing-library/svelte";
import App from "../../src/App.svelte";
import { GroupSelectApp } from "../../src/state/app";
import { createBridge, type Bridge } from "./bridge";
import { fakeFiles, MemoryBackend } from "./files";

export interface Mounted {
  app: GroupSelectApp;
  bridge: Bridge;
  backend: MemoryBackend;
  files: ReturnType<typeof fakeFiles>;
  ui: { container: HTMLElement; unmount: () => void };
}

/** The whole app on the real engine, in jsdom. */
export async function mountApp(): Promise<Mounted> {
  const bridge = createBridge();
  const backend = new MemoryBackend();
  const files = fakeFiles(backend);
  const app = new GroupSelectApp(bridge.client, files);
  const ui = render(App, { props: { app } });
  await bridge.client.ready;
  return { app, bridge, backend, files, ui };
}

/** jsdom does no layout: give lists and their items boxes (columns of rows). */
export function stubLayout(): () => void {
  const original = Element.prototype.getBoundingClientRect;
  Element.prototype.getBoundingClientRect = function (this: Element): DOMRect {
    const rect = (left: number, top: number, w: number, h: number): DOMRect =>
      ({ left, top, right: left + w, bottom: top + h, width: w, height: h, x: left, y: top, toJSON() {} }) as DOMRect;
    const el = this as HTMLElement;
    const list = el.matches?.("ul[data-draglist]") ? el : null;
    if (list) {
      const all = [...document.querySelectorAll("ul[data-draglist]")];
      return rect(all.indexOf(list) * 200, 0, 180, 2000);
    }
    const li = el.matches?.("li.item") ? el : null;
    if (li) {
      const ul = li.parentElement as HTMLElement;
      const col = [...document.querySelectorAll("ul[data-draglist]")].indexOf(ul);
      const row = [...ul.querySelectorAll(":scope > li.item")].indexOf(li);
      return rect(col * 200, row * 30, 180, 28);
    }
    return original.call(this);
  };
  return () => {
    Element.prototype.getBoundingClientRect = original;
  };
}
