import { readFileSync } from "node:fs";
import path from "node:path";
import { describe, expect, it } from "vitest";
import { stateColors, theme } from "./theme";

/** WCAG 2.x relative luminance of a #rrggbb color. */
function luminance(hex: string): number {
  const [r, g, b] = [1, 3, 5].map((i) => {
    const c = parseInt(hex.slice(i, i + 2), 16) / 255;
    return c <= 0.04045 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4;
  });
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

function contrast(a: string, b: string): number {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

const textTokens = { text: theme.text, textMuted: theme.textMuted, ...stateColors };
const surfaces = { background: theme.background, panel: theme.panel, panelRaised: theme.panelRaised };

describe("contrast helper", () => {
  it("matches the WCAG reference values", () => {
    expect(contrast("#000000", "#ffffff")).toBeCloseTo(21, 5);
    expect(contrast("#777777", "#ffffff")).toBeCloseTo(4.48, 2);
    expect(contrast("#16181c", "#16181c")).toBe(1);
  });
});

describe("theme contrast (Requirement 18.6)", () => {
  for (const [textName, fg] of Object.entries(textTokens)) {
    for (const [surfaceName, bg] of Object.entries(surfaces)) {
      it(`${textName} on ${surfaceName} is at least 4.5:1`, () => {
        expect(contrast(fg, bg)).toBeGreaterThanOrEqual(4.5);
      });
    }
  }
});

describe("globals.css mirrors theme.ts", () => {
  const css = readFileSync(path.resolve(__dirname, "../app/globals.css"), "utf8");
  // Later declarations win, as in the cascade; only the graphite .dark block uses hex values.
  const vars = new Map(
    [...css.matchAll(/(--[\w-]+):\s*(#[0-9a-fA-F]{6})\s*;/g)].map((m) => [m[1], m[2].toLowerCase()]),
  );
  const expected: Record<string, string> = {
    "--background": theme.background,
    "--card": theme.panel,
    "--panel": theme.panel,
    "--popover": theme.panelRaised,
    "--panel-raised": theme.panelRaised,
    "--border": theme.border,
    "--primary": theme.accent,
    "--foreground": theme.text,
    "--card-foreground": theme.text,
    "--popover-foreground": theme.text,
    "--muted-foreground": theme.textMuted,
    ...Object.fromEntries(Object.entries(stateColors).map(([k, v]) => [`--state-${k}`, v])),
  };

  it.each(Object.entries(expected))("%s equals %s", (name, value) => {
    expect(vars.get(name)).toBe(value.toLowerCase());
  });

  it("exposes panel and state tokens as Tailwind colors", () => {
    for (const name of ["panel", "panel-raised", ...Object.keys(stateColors).map((k) => `state-${k}`)]) {
      expect(css).toContain(`--color-${name}: var(--${name});`);
    }
  });
});
