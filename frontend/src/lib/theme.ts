/** Dark graphite theme tokens. Mirrored in globals.css; the contrast test (task 9.15) imports these. */
export const theme = {
  background: "#16181c",
  panel: "#1e2127",
  panelRaised: "#272b33",
  border: "#363b45",
  text: "#e6e8eb",
  textMuted: "#a3aab5",
} as const;

export const stateColors = {
  healthy: "#2dd4bf",
  degraded: "#f59e0b",
  failed: "#f87171",
  recovering: "#60a5fa",
  idle: "#9ca3af",
} as const;

export type NodeStateName = keyof typeof stateColors;

/** Monospace stack for port labels. */
export const monoFont = 'var(--font-geist-mono), ui-monospace, "SF Mono", Menlo, monospace';
