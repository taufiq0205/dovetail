import { describe, expect, it } from "vitest";
import { DEMO_STAGES } from "@/lib/guide";
import { formatElapsed, presenterKeyAction, type PresenterKeyContext } from "./presenter";

const ctx: PresenterKeyContext = { busy: false, demoCompleted: [], paletteOpen: false };
const press = (key: string, init: KeyboardEventInit = {}, target?: Element) => {
  const e = new KeyboardEvent("keydown", { key, bubbles: true, cancelable: true, ...init });
  if (target) Object.defineProperty(e, "target", { value: target });
  return e;
};
const el = (html: string) => {
  const d = document.createElement("div");
  d.innerHTML = html;
  return d.firstElementChild!;
};

describe("presenterKeyAction", () => {
  it.each([[" "], ["ArrowRight"]])("%j steps", (k) => expect(presenterKeyAction(press(k), ctx)).toBe("step"));
  it.each([["ArrowLeft"], ["r"], ["R"]])("%j resets", (k) => expect(presenterKeyAction(press(k), ctx)).toBe("reset"));
  it("ignores other keys", () => expect(presenterKeyAction(press("x"), ctx)).toBeNull());
  it("ignores editable targets", () => {
    for (const html of ["<input>", "<textarea></textarea>", "<select></select>", '<div contenteditable="true"></div>']) {
      expect(presenterKeyAction(press("r", {}, el(html)), ctx)).toBeNull();
    }
  });
  it("ignores Ctrl, Meta and Alt but allows Shift", () => {
    for (const m of ["ctrlKey", "metaKey", "altKey"]) expect(presenterKeyAction(press("ArrowRight", { [m]: true }), ctx)).toBeNull();
    expect(presenterKeyAction(press("R", { shiftKey: true }), ctx)).toBe("reset");
  });
  it("ignores Space on a focused button, which already clicks it", () => {
    expect(presenterKeyAction(press(" ", {}, el("<button>x</button>")), ctx)).toBeNull();
    expect(presenterKeyAction(press("ArrowRight", {}, el("<button>x</button>")), ctx)).toBe("step");
  });
  it("ignores everything while busy or with the palette open", () => {
    for (const k of [" ", "r"]) {
      expect(presenterKeyAction(press(k), { ...ctx, busy: true })).toBeNull();
      expect(presenterKeyAction(press(k), { ...ctx, paletteOpen: true })).toBeNull();
    }
  });
  it("loops to reset after the last stage instead of stepping", () => {
    const all = { ...ctx, demoCompleted: DEMO_STAGES };
    expect(presenterKeyAction(press(" "), all)).toBe("reset");
    expect(presenterKeyAction(press("ArrowRight"), all)).toBe("reset");
    expect(presenterKeyAction(press("r"), all)).toBe("reset");
    expect(presenterKeyAction(press(" ", { repeat: true }), all)).toBeNull();
    expect(presenterKeyAction(press(" "), { ...all, busy: true })).toBeNull();
  });
  it("ignores key repeat", () => expect(presenterKeyAction(press(" ", { repeat: true }), ctx)).toBeNull());
});

it("formatElapsed pads mm:ss", () => {
  expect(formatElapsed(5)).toBe("00:05");
  expect(formatElapsed(125)).toBe("02:05");
});
