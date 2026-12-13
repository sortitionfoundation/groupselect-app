/** Participant hover text: fetched after a short delay, cached by row position. */
import type { GroupSelectApp } from "./app";

export class ParticipantTips {
  tip = $state<{ text: string; x: number; y: number } | null>(null);
  private cache = new Map<number, string>();
  private timer: ReturnType<typeof setTimeout> | undefined;
  private wanted = -1;
  private pointer = { x: 0, y: 0 };

  constructor(
    private readonly app: GroupSelectApp,
    private readonly delayMs = 300,
  ) {}

  /** Forget cached texts (the data changed). */
  clear(): void {
    this.cache.clear();
    this.hide();
  }

  track(ev: { clientX: number; clientY: number }): void {
    this.pointer = { x: ev.clientX, y: ev.clientY };
  }

  show(row: number): void {
    clearTimeout(this.timer);
    this.tip = null;
    this.wanted = row;
    this.timer = setTimeout(async () => {
      let text = this.cache.get(row);
      if (text === undefined) {
        try {
          text = (await this.app.client.call("participants.tooltip", { row_position: row })).text ?? "";
        } catch {
          return;
        }
        this.cache.set(row, text);
      }
      if (this.wanted === row && text) this.tip = { text, x: this.pointer.x + 14, y: this.pointer.y + 14 };
    }, this.delayMs);
  }

  hide(): void {
    clearTimeout(this.timer);
    this.wanted = -1;
    this.tip = null;
  }
}

/** The row position a results label such as "Ann Lee (12)" refers to (labels are 1-based). */
export function positionOfLabel(label: string): number | null {
  const m = /\((\d+)\)$/.exec(label) ?? /^(\d+)$/.exec(label);
  return m ? Number(m[1]) - 1 : null;
}
