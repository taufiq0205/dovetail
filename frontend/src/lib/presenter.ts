import { DEMO_STAGES } from "@/lib/guide";

export const TIMER_BUDGET_S = 120;

export interface PresenterKeyContext {
  /** A step or reset request is in flight, or the demo is running. */
  busy: boolean;
  demoCompleted: readonly string[];
  paletteOpen: boolean;
}

const EDITABLE = "input, textarea, select, [contenteditable]:not([contenteditable='false'])";

/** Which demo action a key press triggers, or null when it must be ignored. */
export function presenterKeyAction(e: KeyboardEvent, ctx: PresenterKeyContext): "step" | "reset" | null {
  if (ctx.paletteOpen || ctx.busy || e.defaultPrevented || e.repeat) return null;
  if (e.metaKey || e.ctrlKey || e.altKey) return null;
  const target = e.target instanceof Element ? e.target : null;
  if (target?.closest(EDITABLE)) return null;
  // Space on a focused button or link already clicks it; handling it too would fire twice.
  if (e.key === " " && target?.closest("button, a[href], [role='button']")) return null;
  if (e.key === " " || e.key === "ArrowRight") {
    // After the last stage the demo loops: the same keys start it again.
    return DEMO_STAGES.every((s) => ctx.demoCompleted.includes(s)) ? "reset" : "step";
  }
  if (e.key === "ArrowLeft" || e.key.toLowerCase() === "r") return "reset";
  return null;
}

export const formatElapsed = (seconds: number) =>
  `${String(Math.floor(seconds / 60)).padStart(2, "0")}:${String(seconds % 60).padStart(2, "0")}`;
