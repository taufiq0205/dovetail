/** Near-black theme tokens. Mirrored in globals.css; theme.test.ts checks mirror and contrast. */
export const theme = {
  background: "#08090a",
  panel: "#0f1011",
  panelRaised: "#141516",
  border: "#23252a",
  text: "#f7f8f8",
  textMuted: "#8a8f98",
  accent: "#5e6ad2",
} as const;

export const stateColors = {
  healthy: "#4cb782",
  degraded: "#f2994a",
  failed: "#eb5757",
  recovering: "#7170ff",
  idle: "#9ca3af",
} as const;

export type NodeStateName = keyof typeof stateColors;

/** Monospace stack for port labels. */
export const monoFont = 'var(--font-geist-mono), ui-monospace, "SF Mono", Menlo, monospace';
