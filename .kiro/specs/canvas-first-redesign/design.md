# Design Document

## Overview

The Editor changes from a five-region grid (`AppShell`) to a full-viewport React Flow canvas with floating chrome, following prototype variant B (`prototype/ui-redesign`, commit `3fd71c4`). The change is presentation-only. Stores (`useGraphStore`), hooks (`useGraphActions`, `useEventStream`), API calls and every existing panel component stay. Panels are re-hosted inside floating shells, and the theme tokens are swapped for a near-black palette with Inter.

Scope rules for the implementation:

- Branch `feature/canvas-first-redesign` from an up-to-date `main`. Nothing from `prototype/ui-redesign` is merged; prototype code is copied by hand where noted.
- No new dependencies. Icons come from `lucide-react`, the sparkline from `recharts`, tooltips from `@base-ui/react` through `components/ui/tooltip`, entrance animations from `tw-animate-css`. All are in `frontend/package.json`.
- No new store state, no new hooks, no wrapper abstractions. New files exist only where a component has no current home: the command palette, the recovery card, and the custom edge.
- `app/page.tsx` keeps rendering `<Editor />`. It reads no runtime data, so Next 16 Cache Components needs no new `Suspense` boundary.

### Prototype lessons applied

| Lesson | Where it applies |
| --- | --- |
| Tailwind v4 reads CSS variables as `bg-(--var)`, not `bg-[--var]` | Any raw-variable utility. Prefer the named theme colors (`bg-panel`, `text-state-failed`) that `globals.css` already maps. |
| Values exported from a `"use client"` module cannot be read in a server component | Tokens stay in `globals.css` and `lib/theme.ts` (no `"use client"`). `layout.tsx` (server) imports only `next/font`. |
| Tooltip portals render outside any token root | Tokens move to the global `.dark` block on `<html>`, so portaled tooltips and the palette inherit them. The prototype's literal-color `Tip` is not needed. |
| base-ui `TooltipTrigger` takes a `render` prop | `<TooltipTrigger render={<button …/>} />` in the toolbar. |
| This `@xyflow/react` version has no `colorMode` prop | Canvas theming goes through `--xy-*` CSS variables in `globals.css`. |
| SMIL `animateMotion` ignores `prefers-reduced-motion` | The travelling dot gets `motion-reduce:hidden`. |
| Next 16 Cache Components needs `Suspense` around runtime data | Not triggered: no route reads `searchParams`, cookies or headers. |

## Architecture

```mermaid
graph TD
  Page["app/page.tsx (server)"] --> Editor["editor.tsx (client)"]
  Editor --> Provider[ReactFlowProvider]
  Provider --> Shell["layout/app-shell.tsx (client)"]
  Shell --> Canvas["canvas/canvas.tsx"]
  Shell --> TopBar["panels/top-bar.tsx: pill, Actions, Run, messages, palette"]
  TopBar --> Palette["panels/command-palette.tsx (new)"]
  Shell --> Toolbar["Toolbar (inside app-shell)"]
  Toolbar --> LibPop["Library popover: OrganLibrary"]
  Toolbar --> HistPop["History popover: EventLog"]
  Shell --> InspectorCard["EditorInspector card: Inspector + Failure/Transplant/Reconstruct controls"]
  Shell --> Recovery["panels/recovery-card.tsx (new): sparkline, RunComparison, VitalSignsList"]
  Canvas --> FlowEdge["canvas/flow-edge.tsx (new)"]
```

Layering, back to front, all inside one `relative h-screen w-screen overflow-hidden` root:

| Layer | Position | Content |
| --- | --- | --- |
| Canvas | `absolute inset-0` | `<Canvas />` |
| Identity pill | top-left | "Dovetail / rev-id" + Live_Dot |
| Message area | top-center, below the pill row | request error and validation errors, `role="alert"` |
| Actions + Run | top-right | Actions ⌘K button, primary Run button |
| Toolbar | left, vertically centered | Add node, Event history, Fit view |
| Popover | right of toolbar | Library_Popover or History_Popover |
| Inspector_Card | right, below top-right group | only while a node is selected |
| Recovery_Card | bottom-right | compact view or Recovery_Details |
| Command_Palette | `fixed inset-0 z-50` | backdrop + list |

The canvas connection refusal stays inside React Flow as a `<Panel>`, moved from `top-center` to `bottom-center` so it does not collide with the message area.

## Components and Interfaces

### File change list

| File | Change |
| --- | --- |
| `app/layout.tsx` | Replace `Geist` with `Inter({ subsets: ["latin"], variable: "--font-sans" })`. Keep `Geist_Mono`. |
| `app/globals.css` | New token values, `surface-float` utility, motion keyframes, node stagger, React Flow variables, reduced-motion kill switch. |
| `lib/theme.ts` | New values; add `accent`. |
| `lib/theme.test.ts` | Add `--primary: theme.accent` to the mirror map. Contrast loop unchanged. |
| `components/layout/app-shell.tsx` | Rewrite as floating layout with the toolbar and popover state. |
| `components/editor.tsx` | Wire new slots; `EditorInspector` renders the card and is exported; add `EditorRecovery`, `EditorEventLog`, `onAddNode`. |
| `components/panels/top-bar.tsx` | Becomes the floating top chrome. Vitals move out. |
| `components/panels/command-palette.tsx` | New. |
| `components/panels/recovery-card.tsx` | New. Receives `VitalSignsList` moved from `top-bar.tsx`. Holds the local `CountUp` and the stage bars. |
| `vitest.setup.ts` | Add a `window.matchMedia` stub (jsdom has none) that reports reduced motion, so `CountUp` renders final values in every test by default. |
| `components/panels/event-panel.tsx` | Export `EventLog`, `RunComparison`, `STAGES`, `formatMetric`; delete the unused `EventPanel` wrapper. |
| `components/panels/organ-library.tsx` | Export `NODE_TYPES`. Drop the outer `ScrollArea h-full` (the popover scrolls). |
| `components/canvas/canvas.tsx` | `styleEdges` sets `type: "flow"` and `data.route`; extract `buildNode`; register `edgeTypes`; key by revision; dotted background; refusal panel to `bottom-center`. |
| `components/canvas/flow-edge.tsx` | New custom edge. |
| `components/canvas/status-badge.tsx` | Borderless restyle; pulse halo on non-healthy states. |
| `components/canvas/nodes/node-shell.tsx` | New surface styling and entrance animation classes. |
| Tests | See Testing Strategy. |

### AppShell (`layout/app-shell.tsx`, `"use client"`)

```tsx
interface AppShellProps {
  topBar: ReactNode;        // renders its own absolutely positioned pieces
  organLibrary: ReactNode;
  canvas: ReactNode;
  inspector: ReactNode;     // EditorInspector returns null when nothing is selected
  eventLog: ReactNode;
  recovery: ReactNode;
}

type Tool = "library" | "history" | null;

export function AppShell({ topBar, organLibrary, canvas, inspector, eventLog, recovery }: AppShellProps) {
  const [tool, setTool] = useState<Tool>(null);
  const { fitView } = useReactFlow();
  const toggle = (t: Exclude<Tool, null>) => setTool((cur) => (cur === t ? null : t)); // R5.2, R5.3
  return (
    <div className="relative h-screen w-screen overflow-hidden bg-background text-foreground">
      <main data-region="canvas" className="absolute inset-0">{canvas}</main>
      {topBar}
      <nav data-region="toolbar" aria-label="Canvas tools" className="surface-float absolute left-4 top-1/2 flex -translate-y-1/2 flex-col gap-1 p-1">
        <ToolButton label="Add node" icon={Plus} active={tool === "library"} onClick={() => toggle("library")} />
        <ToolButton label="Event history" icon={History} active={tool === "history"} onClick={() => toggle("history")} />
        <ToolButton label="Fit view" icon={Maximize} onClick={() => void fitView()} />
      </nav>
      {tool && (
        <div key={tool} data-region={tool === "library" ? "organ-library" : "event-panel"}
             className="surface-float absolute left-16 top-1/2 max-h-[70vh] w-72 -translate-y-1/2 overflow-y-auto animate-in fade-in slide-in-from-left-2 duration-200">
          {tool === "library" ? organLibrary : eventLog}
        </div>
      )}
      {inspector}
      <section data-region="recovery" className="absolute bottom-4 right-4">{recovery}</section>
    </div>
  );
}
```

`ToolButton` is a local function component in the same file: a `Tooltip` whose `TooltipTrigger render={<button aria-label={label} aria-pressed={active} …><Icon /></button>}` and `TooltipContent side="right"`. `aria-pressed` is set only for the two toggles.

The `min-w-[1280px]` grid constraint is removed.

### TopBar (`panels/top-bar.tsx`)

Props change: `vitalSigns` and `majorityBaseline` are removed (they move to the Recovery_Card), and `onAddNode` is added.

```ts
export interface TopBarProps {
  activeRevisionId: string | null;
  lastWorkingRevisionId: string | null;
  connection: ConnectionStatus;
  onSubmit: () => void;
  onRun: () => void;
  onRollback: () => void;
  onRunDemo: () => void;
  onResetDemo: () => void;
  onAddNode: (kind: NodeKind) => void;
  demoRunning?: boolean;
  pending: boolean;
  validationErrors?: (ValidationError | SchemaViolation)[];
  requestError?: string | null;
}
```

Rendered pieces:

- **Identity_Pill** (`surface-float absolute left-4 top-4 h-9`): `Dovetail`, a `/` separator in `text-muted-foreground`, `activeRevisionId ?? "—"` in `font-mono`, then `LiveDot`.
- **LiveDot**: `role="status"`, `aria-label={`Event stream: ${meta.label}`}`, `data-connection={status}`. `CONNECTION_META` gains a `dot` class: `open → bg-state-healthy`, `connecting → bg-state-recovering`, `closed → bg-state-failed`. Only `open` renders the `animate-ping motion-reduce:hidden` halo span.
- **Actions button + Run_Button** (`absolute right-4 top-4 flex gap-2`): Actions is `variant="outline"` with a `<kbd>⌘K</kbd>`; Run is the only default (primary) `Button`, labelled "Run", `disabled={pending || !activeRevisionId}` (existing Top_Bar rule; covers R4.3).
- **Message area** (`absolute left-1/2 top-16 -translate-x-1/2`): rendered only when there is a message. `<div role="alert" className="surface-float …">` with one `<p>` for `requestError` and one `<li>` per validation error. This replaces `summarize()`, which only showed the first error (R8.1).
- **CommandPalette**, with `open` state owned here.

```ts
const errorText = (e: ValidationError | SchemaViolation) => ("detail" in e ? e.detail : `${e.path}: ${e.message}`);

const actions: PaletteAction[] = [
  { label: "Submit graph", onSelect: onSubmit, disabled: pending },
  { label: "Run test split", onSelect: onRun, disabled: pending || !activeRevisionId },
  { label: "Roll back", onSelect: onRollback, disabled: pending || !lastWorkingRevisionId },
  { label: demoRunning ? "Running demo…" : "Run demo", onSelect: onRunDemo, disabled: pending || demoRunning },
  { label: "Reset demo", onSelect: onResetDemo, disabled: pending || demoRunning },
  ...NODE_TYPES.map((t) => ({ label: `Add ${t.label}`, onSelect: () => onAddNode(t.kind) })),
];
```

The disabled expressions are copied from the current buttons, so palette availability and the old Top_Bar stay identical (R3.7).

Keyboard shortcut, in a `useEffect` on `window`:

```ts
const onKey = (e: KeyboardEvent) => {
  if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") { e.preventDefault(); setOpen((o) => !o); }
};
```

### CommandPalette (`panels/command-palette.tsx`, new, `"use client"`)

```ts
export interface PaletteAction { label: string; onSelect: () => void; disabled?: boolean }

/** Case-insensitive substring match, order preserved (R3.5). */
export function filterActions(actions: readonly PaletteAction[], query: string): PaletteAction[] {
  const q = query.trim().toLowerCase();
  return actions.filter((a) => a.label.toLowerCase().includes(q));
}

/** Arrow-key highlight move, clamped to the list (R3.8). Returns 0 for an empty list. */
export function moveHighlight(index: number, delta: number, length: number): number {
  return length === 0 ? 0 : Math.min(length - 1, Math.max(0, index + delta));
}

export function CommandPalette({ open, onClose, actions }: { open: boolean; onClose: () => void; actions: PaletteAction[] }): JSX.Element | null;
```

Behavior:

- Returns `null` when closed. Query and highlight reset on each open: the parent renders `{open && <CommandPalette …/>}` so local state starts fresh.
- Backdrop `fixed inset-0 z-50 bg-black/50 animate-in fade-in` with `onClick={onClose}` (R3.3). The dialog panel stops propagation, has `role="dialog" aria-modal="true" aria-label="Actions"`, and uses `animate-in fade-in zoom-in-95 slide-in-from-top-2`.
- The input has `autoFocus` (R3.1), `role="combobox"`, `aria-expanded="true"`, `aria-controls` pointing at the list, and `aria-activedescendant` set to the highlighted option id.
- The list is `role="listbox"`. Each option is `role="option"` with `aria-selected={i === highlight}` and `aria-disabled={disabled}`.
- `onKeyDown` on the input: `ArrowDown` → `moveHighlight(h, 1, n)`, `ArrowUp` → `moveHighlight(h, -1, n)`, `Enter` → `run(matches[h])`, `Escape` → `onClose()`. Changing the query resets the highlight to 0.
- `run(a)`: if `a` exists and is not disabled, call `a.onSelect()`, then `onClose()` (R3.6). A disabled option does nothing on click or Enter.
- When nothing matches, render a single "No matching actions" line.

### RecoveryCard (`panels/recovery-card.tsx`, new, `"use client"`)

```ts
export interface RecoveryPoint { stage: (typeof STAGES)[number]; metric: number }
export interface RecoverySummary { points: RecoveryPoint[]; delta: number | null }

/** Stages with a metric, in STAGES order; delta is latest minus baseline when both exist (R7.1, R7.2). */
export function recoverySummary(comparison: Comparison | null): RecoverySummary {
  const byStage = new Map(comparison?.rows.map((r) => [r.stage, r.primary_metric]));
  const points = STAGES.flatMap((stage) => {
    const metric = byStage.get(stage);
    return metric == null ? [] : [{ stage, metric }];
  });
  const baseline = points.find((p) => p.stage === "baseline");
  const latest = points.at(-1);
  return { points, delta: baseline && latest ? latest.metric - baseline.metric : null };
}

export function RecoveryCard({ comparison, vitalSigns }: { comparison: Comparison | null; vitalSigns: VitalSigns | null }): JSX.Element;
export function VitalSignsList(props: { vitals: VitalSigns | null; majorityBaseline: number | null }): JSX.Element; // moved verbatim from top-bar.tsx
```

Compact view (`surface-float w-80 p-3`):

- Header: "Recovery" and, when `delta != null`, `{sign}<CountUp value={Math.abs(delta)} /> vs baseline` in `font-mono`, with sign `+`, `−` or `±` for zero (R7.2, R11.8).
- Body when `points.length > 0`: a recharts `AreaChart` at fixed `width={296} height={40}` (fixed size renders in jsdom, same approach as the existing `BarChart`), `isAnimationActive={false}`, stroke `theme.accent`, wrapped in `role="img" aria-label="Primary metric by stage"`. Below it, a 4-column `<ol>` with one `<li data-stage>` per `STAGES` entry, ported from variant B:
  - A stage bar that shows stage progress, not the metric value, as in variant B: track `h-1 overflow-hidden rounded-full bg-white/10`, fill `l-grow h-full w-full` with `style={{ animationDelay: `${i * 150}ms` }}` (R11.9). Every stage that has run is filled fully; the fill is `bg-primary` for the latest point and `bg-white/25` for earlier ones. A stage that has not run renders the empty track only. Value-width bars were rejected: the four stage metrics sit near 0.93, so the bars would look identical, and the exact numbers already show below each bar and in the sparkline.
  - The stage name in `text-[11px] text-muted-foreground`.
  - The metric as `<CountUp value={metric} />` in `font-mono text-[13px]` (R11.8), or `—` for a stage that has not run.

`CountUp` is a local component in `recovery-card.tsx`, adapted from the prototype `CountUp` in `shared.tsx`. The prototype called `setN` inside `useEffect` and restarted from zero on every value change. This version reads reduced motion through `useSyncExternalStore`, so it never calls `setState` synchronously in an effect (the repo's `react-hooks/set-state-in-effect` lint rule rejects that), and it tweens once, on mount:

```tsx
const REDUCE = "(prefers-reduced-motion: reduce)";
// jsdom and old browsers lack matchMedia; treat that as "motion allowed".
const subscribeReduced = (cb: () => void) => {
  const mq = window.matchMedia?.(REDUCE);
  mq?.addEventListener("change", cb);
  return () => mq?.removeEventListener("change", cb);
};
const prefersReduced = () => window.matchMedia?.(REDUCE).matches ?? false;

/** Counts from 0 to value once on mount (ease-out cubic); later value changes show directly (R11.8, R11.10). */
function CountUp({ value, ms = 900 }: { value: number; ms?: number }) {
  const reduced = useSyncExternalStore(subscribeReduced, prefersReduced, () => false);
  const [p, setP] = useState(0); // tween progress 0..1
  useEffect(() => {
    if (reduced) return;
    let raf = 0;
    const start = performance.now();
    const tick = (t: number) => {
      const next = Math.min(1, (t - start) / ms);
      setP(next); // inside a rAF callback, not synchronously in the effect
      if (next < 1) raf = requestAnimationFrame(tick);
    };
    raf = requestAnimationFrame(tick);
    return () => cancelAnimationFrame(raf);
  }, [reduced, ms]);
  const shown = reduced || p >= 1 ? value : value * (1 - (1 - p) ** 3);
  return <>{formatMetric(shown)}</>;
}
```

Behavior notes:

- Reduced motion: `reduced` is true on the first client render, so `shown === value` immediately and no frame is scheduled (R11.10). During hydration React first uses the server snapshot (`false`), then re-renders with the client snapshot; the effect cleanup cancels any frame the first pass scheduled.
- The tween scales the current `value`, so a value that changes mid-tween animates toward the new value. After `p` reaches 1 the component shows `value` as-is, so live updates from the Event_Stream do not replay the count from zero.
- The stage bars use CSS only. The global reduced-motion kill switch sets `animation: none`, so a bar renders at its final width with no fill motion (R11.7).
- Body when `points.length === 0`: "Run the baseline on the test split to start the comparison." (R7.3). A non-null comparison with no metrics counts as empty too.
- A "Details" `Button variant="ghost"` with `aria-expanded={expanded}` and `aria-controls="recovery-details"` toggles local `expanded` state (R7.4, R7.8, R7.9).

Recovery_Details (`id="recovery-details"`, card widens to `w-[480px]`, content `max-h-[60vh] overflow-y-auto animate-in fade-in slide-in-from-bottom-2`):

- `<RunComparison comparison={comparison} />` from `event-panel.tsx`: full table, Majority_Class_Baseline, beats-majority badge and reconstruction metrics (R7.5).
- `<VitalSignsList vitals={vitalSigns} majorityBaseline={comparison?.majority_class_baseline ?? null} />`, which already renders `—` when vitals are absent (R7.6, R7.7).


### Editor wiring (`editor.tsx`)

```tsx
function EditorTopBar() {
  // ...existing handlers unchanged...
  const { screenToFlowPosition } = useReactFlow();
  const onAddNode = useCallback((kind: NodeKind) => {
    const { nodes, addNode } = useGraphStore.getState();
    addNode(buildNode({ kind }, screenToFlowPosition({ x: window.innerWidth / 2, y: window.innerHeight / 2 }), nodes));
  }, [screenToFlowPosition]);
  return <TopBar /* existing props minus vitals */ onAddNode={onAddNode} />;
}

export function EditorInspector({ organs, candidate, onTrained }: …) {
  // existing node/organ/actions selection unchanged
  const selectNode = useGraphStore((s) => s.selectNode);
  if (!node) return null;                                    // R6.1
  return (
    <aside data-region="inspector" aria-label="Inspector"
           className="surface-float absolute right-4 top-16 max-h-[calc(100vh-6rem)] w-80 overflow-y-auto animate-in fade-in slide-in-from-right-2 duration-200">
      <Button variant="ghost" size="icon-sm" aria-label="Close inspector" onClick={() => selectNode(null)} className="absolute right-2 top-2"><X /></Button>
      <Inspector node={node} organ={organ} actions={actions} />
    </aside>
  );
}

function EditorEventLog() { return <EventLog events={useGraphStore((s) => s.events)} />; }
function EditorRecovery() {
  const comparison = useGraphStore((s) => s.comparison);
  const vitalSigns = useGraphStore((s) => s.vitalSigns);
  return <RecoveryCard comparison={comparison} vitalSigns={vitalSigns} />;
}
```

`Editor()` keeps its organ fetching, injection refetch (R9.4), initial load and candidate state. It passes `eventLog={<EditorEventLog />}` and `recovery={<EditorRecovery />}` to `AppShell`. The Inspector component's own "Select a node" empty state stays, because `inspector.test.tsx` covers it, but the Editor no longer reaches it.

The Inspector card is anchored at `top-16` and the Recovery_Card at `bottom-4`. When both are tall, the Inspector's `max-h` stops it from covering the Run button; overlap with an expanded Recovery_Details is accepted. Both are dismissible.

### Canvas (`canvas/canvas.tsx`)

`buildNode` is extracted from `onDrop` so drag-and-drop and the palette share one path:

```ts
export function buildNode(payload: DragPayload, position: XYPosition, nodes: readonly GraphNode[]): GraphNode {
  const id = nextNodeId(payload.organ?.organ_id ?? payload.kind.toLowerCase(), nodes);
  return { id, type: payload.kind, position, data: { contract: contractFor(id, payload), state: "Idle", failureReason: null, modelFamily: payload.organ?.model_family } };
}
// onDrop: addNode(buildNode(payload, screenToFlowPosition({ x: event.clientX, y: event.clientY }), useGraphStore.getState().nodes));
```

`styleEdges` keeps its signature and identity rule. Routed edges gain `type: "flow"` and `data.route`, and `animated` is always `false` because `FlowEdge` owns the motion:

```ts
export type Route = "healthy" | "degraded" | "failed";
const ROUTE: Partial<Record<NodeState, Route>> = { Healthy: "healthy", Degraded: "degraded", Failed: "failed" };

// For source state Failed: existing label "✕", ariaLabel, labelStyle, labelBgStyle and markerEnd are kept,
//   style { stroke: highlighted ? HIGHLIGHT : FAILED, strokeDasharray: "6 4", strokeWidth: highlighted ? 3 : 2 }.
// For Degraded: style { stroke: highlighted ? HIGHLIGHT : "var(--state-degraded)", strokeDasharray: "4 4", strokeWidth }.
// For Healthy: style { stroke: highlighted ? HIGHLIGHT : FLOW_COLOR, strokeWidth }, no dasharray.
// No route and not highlighted: return e unchanged (same object).
// No route but highlighted: existing highlight style, no type change.
// Every routed edge: { ...e, type: "flow", animated: false, data: { ...e.data, route } }.
```

Degraded edges change from solid-animated to dashed-marching, as R11.3 requires.

Other canvas changes:

- `edgeTypes` from `flow-edge.tsx` is passed to `<ReactFlow edgeTypes={edgeTypes}>`. It is module-level, like `nodeTypes`.
- `<Background variant={BackgroundVariant.Dots} gap={22} size={1} />`. Colors come from `--xy-background-pattern-color` in CSS.
- `<Controls />` stays (zoom buttons, bottom-left, clear of the Recovery_Card), restyled with `--xy-controls-*` variables.
- **Entrance on revision load (R11.5):** `const revision = useGraphStore((s) => s.displayedRevisionId)` and `<ReactFlow key={revision ?? "draft"} …>`. Changing the revision remounts the node elements, so the CSS entrance replays. `// shortcut: remount also refits the viewport after Submit (displayedRevisionId changes); add a load counter to the store if that annoys users.`

### FlowEdge (`canvas/flow-edge.tsx`, new)

Ported from the prototype `FlowEdge`. It passes React Flow's label and marker props through so the failed-edge semantics survive (R11.4).

```tsx
export function FlowEdge({ id, sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition,
  style, markerEnd, label, labelStyle, labelBgStyle, data }: EdgeProps<Edge<{ route?: Route }>>) {
  const [path, labelX, labelY] = getBezierPath({ sourceX, sourceY, targetX, targetY, sourcePosition, targetPosition });
  const route = data?.route;
  const delay = (id.length * 0.37) % 2; // stable de-sync of dots without randomness
  return (
    <g data-route={route}>
      <BaseEdge id={id} path={path} style={style} markerEnd={markerEnd} label={label} labelX={labelX} labelY={labelY}
        labelStyle={labelStyle} labelBgStyle={labelBgStyle} className={route && route !== "healthy" ? "edge-march" : undefined} />
      {route === "healthy" && (
        // SMIL ignores prefers-reduced-motion, so hide the dot with CSS.
        <circle r={2.25} className="fill-primary motion-reduce:hidden">
          <animateMotion dur="2.4s" begin={`${delay}s`} repeatCount="indefinite" path={path} />
        </circle>
      )}
    </g>
  );
}
export const edgeTypes = { flow: FlowEdge };
```

### StatusBadge and NodeShell

`StatusBadge` keeps its API, `aria-label="Status: X"`, `data-state`, the icon glyph and the text, so `canvas-components.test.tsx` still passes. Changes:

- `variant="ghost"` (borderless), `gap-1.5 px-0 text-[11px]`.
- The icon glyph is the Status_Dot. Its `aria-hidden` span becomes `relative inline-grid place-items-center`. For Degraded, Failed and Recovering it contains a halo `<span className="absolute inset-0 animate-ping rounded-full bg-current opacity-40 motion-reduce:hidden" />` before the glyph text. The halo is empty, so the span's `textContent` stays the glyph (R11.1).
- `STATE_META` gains `pulse: boolean` (true for Degraded, Failed, Recovering).

`NodeShell` Card classes become `min-w-44 gap-2 overflow-visible rounded-lg border border-border bg-panel-raised transition-[border-color,box-shadow,translate] duration-200 hover:-translate-y-0.5 animate-in fade-in slide-in-from-bottom-2 fill-mode-both`, plus `node-enter` for the stagger hook. Selected nodes get `border-ring shadow-[0_0_0_4px_color-mix(in_oklab,var(--ring)_15%,transparent)]` instead of `ring-2`. `data-node-kind`, port rows and handle aria-labels are unchanged.

### Theme (`lib/theme.ts`, `globals.css`, `layout.tsx`)

```ts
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
```

Contrast was computed with the same WCAG formula as `theme.test.ts`. The lowest pairs are muted on panelRaised (5.63), failed on panelRaised (5.25), recovering on panelRaised (4.76), and white on accent (4.70). All are at least 4.5:1. A `#1c1d1f` hover surface was considered and rejected: recovering on it is only 4.39:1. `--accent` therefore stays equal to `panelRaised`.

In `globals.css`, the Graphite `.dark` block is replaced with the values above, plus `--primary: #5e6ad2`, `--primary-foreground: #ffffff`, and `--ring: #7170ff`. `--secondary`, `--muted`, `--accent` and `--popover` use `panelRaised`, and `--input` uses `border`. Additions:

```css
@utility surface-float {
  border-radius: var(--radius-xl);
  border: 1px solid var(--border);
  background: color-mix(in oklab, var(--panel) 90%, transparent);
  box-shadow: 0 16px 48px rgb(0 0 0 / 0.5);
  backdrop-filter: blur(8px);
}

@keyframes edge-march { to { stroke-dashoffset: -16; } }
.edge-march { animation: edge-march 0.8s linear infinite; }

/* Recovery stage bars fill from empty; copied from the prototype MOTION_CSS. */
@keyframes l-grow { from { transform: scaleX(0); } }
.l-grow { transform-origin: left; animation: l-grow 0.7s cubic-bezier(0.22, 1, 0.36, 1) both; }

/* Staggered node entrance in graph order; DOM order of .react-flow__node follows the nodes array. */
.react-flow__node:nth-child(2) .node-enter { animation-delay: 60ms; }
/* ...nth-child(3..8) at 60 ms steps... */
.react-flow__node:nth-child(n + 9) .node-enter { animation-delay: 480ms; }

/* No colorMode prop in this @xyflow/react version: theme through its CSS variables. */
.react-flow {
  --xy-background-color: transparent;
  --xy-background-pattern-color: rgb(255 255 255 / 0.07);
  --xy-edge-stroke: rgb(255 255 255 / 0.16);
  --xy-controls-button-background-color: var(--panel-raised);
  --xy-controls-button-color: var(--foreground);
  --xy-controls-button-border-color: var(--border);
}

@media (prefers-reduced-motion: reduce) {
  *, *::before, *::after { animation: none !important; transition: none !important; }
}
```

`--font-port` stays `var(--font-geist-mono), …`. `layout.tsx` loads `Inter` with `variable: "--font-sans"`, so the existing `html { @apply font-sans }` picks it up (R10.1). Geist Sans is dropped.

## Data Models

No data model changes. The components read existing types: `Comparison`, `RunComparisonRow`, `VitalSigns`, `RunEvent`, `OrganMetadata`, `NodeKind`, `NodeState`, and `ConnectionStatus`. There are three new UI-local types: `PaletteAction`, `RecoverySummary` and `Route`. `GraphEdge.data` may now carry `route`. `toGraphSpec` builds specs from `source`, `target` and the handles only, so the extra field never reaches the API.

## Error Handling

| Situation | Handling |
| --- | --- |
| Request fails | `useGraphActions` already sets `requestError`. The message area shows it in a `role="alert"` region (R8.2, R8.4). |
| Graph validation fails | Every `ValidationError` and `SchemaViolation` renders as its own list item in the same region, instead of the old first-plus-count summary. Canvas highlights still come from `setHighlights` (R8.1). |
| Connection refused | The existing `refusal` state and `role="alert"` paragraph stay, in a `bottom-center` `<Panel>` (R8.3). |
| Palette action disabled | Click and Enter are no-ops, and `aria-disabled` is set. Handlers are never called while their Top_Bar rule disables them (R3.7). |
| Event stream down | The Live_Dot shows `closed` with "Disconnected, reconnecting". Rollback still fetches the revision directly (existing behavior, R9.2). |
| 404 on initial loads | Unchanged `unlessMissing` handling. The Recovery_Card shows its empty state. |
| Popover content taller than the viewport | Popovers, the Inspector_Card and the Recovery_Details have `max-h` with `overflow-y-auto` (R6.5). |

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system, essentially a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

After reflection, the testable criteria reduce to the pure functions `filterActions`, `moveHighlight`, `recoverySummary` and `styleEdges`, the palette availability rule, the message-area rendering, and the existing theme checks. Run_Button disabling (R4.3) is the same rule as the "Run test split" palette entry, so it folds into Property 2. The empty state (R7.3) is the empty-points case of Property 4. Request errors (R8.2) fold into Property 5. The theme mirror and contrast checks (R10.3, R10.4) become one property over the token set. UI layout, transitions and reduced-motion CSS are covered by example and smoke tests below.

### Property 1: Palette filter is a case-insensitive substring match

For any list of palette actions and any query string, `filterActions(actions, query)` returns exactly the actions whose label contains the trimmed query, ignoring case, in their original order. Changing only the case of the query does not change the result.

**Validates: Requirements 3.5**

### Property 2: Palette and Run button availability follow the Top_Bar rules

For any combination of `pending`, `demoRunning`, `activeRevisionId` (null or set) and `lastWorkingRevisionId` (null or set), the rendered palette marks Submit disabled iff `pending`, Run test split and the Run_Button disabled iff `pending || !activeRevisionId`, Roll back disabled iff `pending || !lastWorkingRevisionId`, Run demo and Reset demo disabled iff `pending || demoRunning`, and every "Add <node kind>" entry enabled. For any disabled entry, activating it does not call its handler.

**Validates: Requirements 3.7, 4.3**

### Property 3: Highlight stays inside the match list

For any list length `n ≥ 0`, any starting index in range, and any sequence of Up/Down moves, applying `moveHighlight` keeps the index in `[0, max(n − 1, 0)]`. A move of +1 from `i < n − 1` gives `i + 1`, and a move of −1 from `i > 0` gives `i − 1`.

**Validates: Requirements 3.8**

### Property 4: Recovery summary matches the comparison

For any comparison (including `null` and comparisons with missing stages or null metrics), `recoverySummary` returns one point per stage that has a non-null metric, in `STAGES` order, with that stage's metric. `delta` equals the last point's metric minus the baseline point's metric when a baseline point exists, and `null` otherwise. When there are no points, the rendered card shows the empty-state message and no sparkline.

**Validates: Requirements 7.1, 7.2, 7.3**

### Property 5: Message area shows every error

For any list of validation errors and schema violations and any request error (null or a string), the message area renders the request error when present and exactly one entry per validation item containing its `detail`, or `path: message` for schema violations. All of these appear inside one `role="alert"` region. When there are no errors and no request error, no region renders.

**Validates: Requirements 8.1, 8.2, 8.4**

### Property 6: Edge styling encodes the route and keeps existing semantics

For any edge list, any assignment of node states, and any highlighted-edge set, `styleEdges` returns an array of the same length and order. For each edge:

- If its source is Failed, it has `data.route = "failed"`, `type = "flow"`, label "✕", the failed aria-label, an arrow `markerEnd`, and a `strokeDasharray`.
- If its source is Degraded, it has `route = "degraded"` and a `strokeDasharray`.
- If its source is Healthy, it has `route = "healthy"` and no `strokeDasharray`.
- If it is highlighted, it has `strokeWidth` 3 and the highlight stroke.
- If it has no route and is not highlighted, it is the same object as the input.
- Every output edge has `animated` false or unchanged from the input.

**Validates: Requirements 11.2, 11.3, 11.4**

### Property 7: Theme tokens are mirrored and readable

For every token in `theme` and `stateColors`, the matching `globals.css` variable holds the same hex value. For every pair of text token (text, textMuted, each state color) and surface token (background, panel, panelRaised), the WCAG contrast ratio is at least 4.5:1.

**Validates: Requirements 10.3, 10.4**

## Testing Strategy

No property-testing library is installed, and R12.1 forbids adding one. Property tests therefore run in plain Vitest. Each one loops at least 100 times over inputs from a small seeded generator (an inline `mulberry32`, so failures reproduce), or enumerates the whole domain when it is finite (Property 2 has 16 combinations; Property 7 is the full token set). Each property test carries the tag comment `// Feature: canvas-first-redesign, Property N: <title>`.

### Property tests

| Property | File | Generator |
| --- | --- | --- |
| 1 | `panels/command-palette.test.tsx` | Random labels from a small alphabet with mixed case; queries are random substrings with randomized case, plus random non-matching strings and whitespace padding. |
| 2 | `panels/top-bar.test.tsx` | Exhaustive 2⁴ boolean combinations. Render `TopBar` with spy handlers, open the palette, check `aria-disabled` and the Run button, click each disabled option, and assert the spy was not called. |
| 3 | `panels/command-palette.test.tsx` | Random `n` in 0–20, a random start index, and 0–30 random ±1 moves, checked against a clamp model. |
| 4 | `panels/recovery-card.test.tsx` | `null` or rows over a random subset of stages, random metric or `null`, random row order, plus a render check for the empty case. |
| 5 | `panels/top-bar.test.tsx` | 0–5 random `ValidationError` / `SchemaViolation` items and an optional request error string. |
| 6 | `canvas/canvas.test.ts` | Random edges over a node pool, random `NodeState` per node (including absent), and a random highlighted subset. |
| 7 | `lib/theme.test.ts` | Existing loops over the full token set, with `--primary: theme.accent` added to the mirror map. |

### Example and smoke tests

- **command-palette.test.tsx**: the Actions button opens the palette with the input focused (R3.1). ⌘K and Ctrl+K each toggle it open and closed (R3.2). Escape and a backdrop click close it (R3.3). The palette lists all five actions and the four "Add" entries (R3.4). Clicking "Run demo" and "Reset demo" calls the demo handlers and closes the palette; this test moves from the old `top-bar.test.tsx` (R3.6, R9.3). ArrowDown then Enter invokes the second action (R3.8). "Add Combiner" calls `onAddNode("Combiner")`.
- **top-bar.test.tsx**: the pill shows "Dovetail", the revision in mono, and "—" without a revision (R2.1, R2.2). The Live_Dot label, distinct dot class and `data-connection` are correct for each of the 3 statuses, and the ping only renders for `open` (R2.3–R2.5). There is exactly one Run button, and it calls `onRun` (R4.1, R4.2). The old vitals tests move to `recovery-card.test.tsx` unchanged apart from the render target (R12.3).
- **recovery-card.test.tsx**: Details expands and collapses with `aria-expanded` toggling (R7.4, R7.8, R7.9). The expanded view contains the comparison table rows, the majority baseline and the beats-majority badge (R7.5). It shows every Vital_Signs field, or "—" placeholders when vitals are absent (R7.6, R7.7). Motion checks:
  - With the default reduced-motion `matchMedia` stub, stage metrics and the delta show their final text on the first render, and `requestAnimationFrame` is never called (spy) (R11.10).
  - With the stub overridden to `matches: false`, the first render shows `0.000` for a stage metric, and `waitFor` sees the final value (R11.8).
  - Each ran stage has a full-width `.l-grow` fill with `animation-delay` of `i * 150ms` in stage order, only the latest ran stage's fill has `bg-primary`, and a stage that has not run has no fill (R11.9).
- **app-shell.test.tsx** (new, rendered inside `ReactFlowProvider`): the canvas region is `absolute inset-0` (R1.1). Floating regions exist (R1.2). Library and history content are absent until toggled. Add node and Event history are mutually exclusive toggles (R1.3, R5.2, R5.3). Each toolbar button has an aria-label (R5.1). Fit view calls `fitView`, with `useReactFlow` mocked through `vi.mock("@xyflow/react", …)` that spreads the real module (R5.8).
- **editor-inspector.test.tsx** (new): `EditorInspector` renders nothing with no selection. It renders the card with the Inspector after `selectNode`. Organ nodes show the Failure, Transplant and Reconstruct controls. The close button clears `selectedNodeId`. The card has `overflow-y-auto` (R6.1–R6.5, R9.5).
- **event-panel.test.tsx**: render `EventLog` and `RunComparison` directly instead of `EventPanel`, with assertions unchanged (R5.7, R12.3).
- **canvas.test.ts / canvas-components.test.tsx**: update `expect(a.animated).toBe(true)` to `expect(a.data?.route).toBe("healthy")`. The refusal, port-label and StatusBadge tests stay as they are (R8.3, R11.1). Add a check that a rendered healthy `flow` edge contains a `circle.motion-reduce\:hidden` and that a failed edge has `.edge-march` (R11.2, R11.3, R11.7).
- **Existing tests** (organ-library, inspector, failure/transplant/reconstruct controls, transplant-section, use-event-stream, store, graph-spec) stay unchanged. They cover R5.4–R5.6, R9.1–R9.6, and the drag payload round trip.
- **e2e/editor.spec.ts** (Playwright, needs the backend, not part of `pnpm test`): update selectors that move. "Active revision" reads the Identity_Pill, library drags open the Library_Popover first, and Submit graph goes through the Command_Palette (R12.3).
- **Smoke checks**: `globals.css` contains the reduced-motion kill switch and the `l-grow` keyframe (R11.7, R11.9). `src/app/prototype` does not exist (R1.5). `git diff main -- frontend/package.json` is empty (R12.1).

### Run before the pull request

`pnpm --dir frontend test`, `pnpm --dir frontend lint`, and `pnpm --dir frontend typecheck` (R12.6). A manual check in the browser covers the animations, the node stagger, the count-up and stage-bar fill, the reduced-motion toggle in devtools, and the tooltip colors. These cannot be asserted in jsdom.
