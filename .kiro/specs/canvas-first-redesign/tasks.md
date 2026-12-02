# Implementation Plan: Canvas-First Redesign

## Overview

Re-host the existing Editor panels in floating chrome over a full-viewport React Flow canvas, following prototype variant B (`prototype/ui-redesign`, commit `3fd71c4`). Work is TypeScript/React in `frontend/`. Order: theme and fonts, canvas, floating top chrome, toolbar and popovers, Inspector card, Recovery card, Editor wiring, test updates, checkpoint, pull request.

Rules for every task:

- No new dependencies. `frontend/package.json` must not change.
- One small commit per task (or per sub-task where a commit is listed), imperative subject of 72 characters or fewer. Run `git status` and `git diff` first, and stage files by name.
- Never stage `.kiro/specs/dovetail-mvp/tasks.meta.json`. It is untracked and must stay untouched.
- Copy prototype code by hand from `git show 3fd71c4:<path>`. Never merge or cherry-pick `prototype/ui-redesign`.
- Load each task's listed skills before starting it; ponytail and i-have-adhd apply throughout. A sub-task without its own `Skills` line uses its parent's list.

## Tasks

- [x] 1. Create the feature branch from an up-to-date main
  - Skills: none beyond the always-on ones (git only, no code).
  - Confirm `git status` shows no tracked changes on `prototype/ui-redesign` (only the untracked `.kiro/specs/canvas-first-redesign/` and `.kiro/specs/dovetail-mvp/tasks.meta.json`).
  - Run `git fetch origin`, `git checkout main`, `git pull --rebase`, then `git checkout -b feature/canvas-first-redesign`. Untracked files carry over unchanged.
  - Confirm `frontend/src/app/prototype` does not exist on the new branch.
  - Stage `.kiro/specs/canvas-first-redesign/.config.kiro`, `requirements.md`, `design.md` and `tasks.md` by name. Commit: `Add canvas-first redesign spec`.
  - _Requirements: 1.5, 12.2_

- [x] 2. Swap the theme tokens and fonts
  - Skills: ponytail, tailwind-design-system, frontend-design.
  - `frontend/src/lib/theme.ts`: replace the Graphite values with the near-black `theme` and `stateColors` from the design, and add `accent: "#5e6ad2"`.
  - `frontend/src/app/globals.css`: replace the `.dark` block values (`--primary`, `--primary-foreground`, `--ring`, and `--secondary`/`--muted`/`--accent`/`--popover` = panelRaised, `--input` = border). Add the `surface-float` utility, the `edge-march` and `l-grow` keyframes (the latter copied from the prototype `MOTION_CSS`), the `.react-flow__node:nth-child(n) .node-enter` stagger delays, the `--xy-*` React Flow variables, and the `prefers-reduced-motion` kill switch.
  - `frontend/src/app/layout.tsx`: replace `Geist` with `Inter({ subsets: ["latin"], variable: "--font-sans" })`; keep `Geist_Mono` and `--font-port`.
  - Commit: `Switch theme to near-black palette and Inter`.
  - _Requirements: 10.1, 10.2, 10.3, 10.4, 11.3, 11.5, 11.7, 11.9_

- [ ] 3. Restyle the canvas
  - Skills: ponytail, react-flow.
  - [ ] 3.1 Add the custom flow edge
    - Create `frontend/src/components/canvas/flow-edge.tsx` with `FlowEdge` and `edgeTypes = { flow: FlowEdge }`, ported from the prototype and passing `style`, `markerEnd`, `label`, `labelStyle` and `labelBgStyle` through `BaseEdge`.
    - Healthy routes render the travelling `<circle className="fill-primary motion-reduce:hidden">` with `animateMotion`; degraded and failed routes get `className="edge-march"`. Wrap in `<g data-route={route}>`.
    - Commit: `Add flow edge with travelling dot and marching dash`.
    - _Requirements: 11.2, 11.3, 11.4, 11.7_

  - [ ] 3.2 Restyle StatusBadge and NodeShell
    - Skills: ponytail, react-flow, shadcn, tailwind-design-system.
    - `canvas/status-badge.tsx`: add `pulse` to `STATE_META` (Degraded, Failed, Recovering); borderless `variant="ghost"`; the glyph span becomes `relative inline-grid place-items-center` with an empty `animate-ping … motion-reduce:hidden` halo for pulsing states. Keep `aria-label`, `data-state`, glyph and text.
    - `canvas/nodes/node-shell.tsx`: apply the new Card classes, entrance classes and `node-enter`, and the selected-state border and shadow in place of `ring-2`. Keep `data-node-kind`, port rows and handle labels.
    - Commit: `Restyle node shell and status badge for the new theme`.
    - _Requirements: 11.1, 11.5, 11.7_

  - [ ] 3.3 Update canvas.tsx: routed edges, buildNode, entrance remount
    - Export `Route` and extend `styleEdges` so routed edges get `type: "flow"`, `animated: false` and `data.route`, with the failed, degraded and healthy styles from the design. Keep the failed label, aria-label, marker and highlight rules; edges with no route and no highlight stay the same object.
    - Extract and export `buildNode(payload, position, nodes)` and call it from `onDrop`.
    - Pass `edgeTypes`, key `<ReactFlow>` by `displayedRevisionId ?? "draft"` with the `shortcut:` comment from the design, switch to the dotted `Background`, and move the refusal `<Panel>` to `bottom-center`.
    - Commit: `Route canvas edges through flow edge and extract buildNode`.
    - _Requirements: 5.5, 8.3, 11.2, 11.3, 11.4, 11.5_

- [ ] 4. Build the floating top chrome
  - Skills: ponytail, shadcn, vercel-react-best-practices.
  - [ ] 4.1 Add the command palette
    - Create `frontend/src/components/panels/command-palette.tsx` with `PaletteAction`, `filterActions`, `moveHighlight` and `CommandPalette` as specified: backdrop click and Escape close, autofocused combobox input, listbox with `aria-selected`/`aria-disabled`, Up/Down/Enter handling, disabled entries are no-ops, "No matching actions" when empty, fade/zoom/slide entrance.
    - Commit: `Add command palette component`.
    - _Requirements: 3.1, 3.3, 3.5, 3.6, 3.7, 3.8, 11.6_

  - [ ] 4.2 Rewrite TopBar as floating chrome
    - `panels/top-bar.tsx`: drop `vitalSigns` and `majorityBaseline` from `TopBarProps` and add `onAddNode`. Render the Identity_Pill, the `LiveDot` (`role="status"`, `data-connection`, per-status `dot` class, ping only for `open`), the Actions ⌘K button, the single primary Run button, the `role="alert"` message area listing the request error and every validation item, and `{open && <CommandPalette …/>}` with the `actions` list from the design. Add the ⌘K / Ctrl+K `window` listener. Remove `summarize()`.
    - Leave `VitalSignsList` exported from `top-bar.tsx` but unrendered; task 7 moves it.
    - `panels/organ-library.tsx`: export `NODE_TYPES` for the palette's "Add" entries.
    - Commit: `Turn top bar into floating pill, actions and run button`.
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 3.2, 3.4, 3.6, 3.7, 4.1, 4.3, 8.1, 8.2, 8.4_

- [ ] 5. Build the toolbar and popovers
  - Skills: ponytail, vercel-composition-patterns.
  - [ ] 5.1 Rewrite AppShell as the floating layout
    - Skills: ponytail, vercel-composition-patterns, shadcn, react-flow.
    - `layout/app-shell.tsx`: new `AppShellProps` (`topBar`, `organLibrary`, `canvas`, `inspector`, `eventLog`, `recovery`), the `Tool` toggle state with mutual exclusion, the toolbar `<nav>` with a local `ToolButton` (`Tooltip` + `TooltipTrigger render={<button aria-label aria-pressed …/>}`, `side="right"`), Fit view through `useReactFlow().fitView`, the keyed popover container with `max-h-[70vh] overflow-y-auto` and entrance classes, and the `recovery` section. Remove `min-w-[1280px]`.
    - Commit: `Rewrite app shell as canvas-first floating layout`.
    - _Requirements: 1.1, 1.2, 1.3, 5.1, 5.2, 5.3, 5.8, 11.6_

  - [ ] 5.2 Fit library and event panel content into popovers
    - `panels/organ-library.tsx`: drop the outer `ScrollArea h-full`; the popover scrolls.
    - `panels/event-panel.tsx`: export `EventLog`, `RunComparison`, `STAGES` and `formatMetric`. Keep the `EventPanel` wrapper until task 8 removes its last caller.
    - Commit: `Export event log pieces and let popovers scroll`.
    - _Requirements: 1.4, 5.4, 5.6, 5.7_

- [ ] 6. Show the Inspector as a selection-only card
  - Skills: ponytail, vercel-composition-patterns, shadcn.
  - `components/editor.tsx`: export `EditorInspector`; return `null` with no selected node; otherwise render the `<aside data-region="inspector">` card with `max-h-[calc(100vh-6rem)] overflow-y-auto`, the entrance classes, and a "Close inspector" ghost icon button calling `selectNode(null)`. Keep the existing node, organ and actions selection, so Failure, Transplant and Reconstruct controls still render for Organ_Nodes.
  - Commit: `Render inspector as a floating selection-only card`.
  - _Requirements: 1.4, 6.1, 6.2, 6.3, 6.4, 6.5, 9.5, 11.6_

- [ ] 7. Add the Recovery card
  - Skills: ponytail, vercel-react-best-practices, tailwind-design-system, shadcn.
  - Create `frontend/src/components/panels/recovery-card.tsx` with `recoverySummary`, `RecoveryCard`, and `VitalSignsList` moved verbatim from `top-bar.tsx` (delete it there).
  - Compact view: header with the signed `CountUp` delta, the fixed-size recharts `AreaChart` sparkline (`isAnimationActive={false}`, `role="img"`), and the 4-column stage `<ol>` with `l-grow` progress bars (full-width fill for every stage that has run, `animationDelay: i * 150ms`, `bg-primary` on the latest point and `bg-white/25` on earlier ones, empty track for stages not run; bar width does not encode the metric) and `CountUp` metrics or `—`. Empty-state message when there are no points.
  - Add the local `CountUp` exactly as in the design: reduced motion via `useSyncExternalStore` with a `matchMedia?.` guard, tween progress set only inside the `requestAnimationFrame` callback (no synchronous `setState` in the effect), final value shown directly under reduced motion and after the first tween.
  - Details ghost button with `aria-expanded` and `aria-controls="recovery-details"`; expanded view widens to `w-[480px]` and shows `RunComparison` and `VitalSignsList` in a `max-h-[60vh] overflow-y-auto` region with entrance classes.
  - Commit: `Add recovery card with count-up metrics and stage bars`.
  - _Requirements: 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 7.8, 7.9, 11.6, 11.7, 11.8, 11.9, 11.10_

- [ ] 8. Wire the Editor into the new shell
  - Skills: ponytail, react-flow, vercel-composition-patterns, pnpm.
  - `components/editor.tsx`: in `EditorTopBar`, add `onAddNode` using `buildNode` and `screenToFlowPosition` at the viewport center, and stop passing vitals. Add `EditorEventLog` and `EditorRecovery`, and pass `inspector`, `eventLog={<EditorEventLog />}` and `recovery={<EditorRecovery />}` to `AppShell`. Keep organ fetching, the injection refetch, the initial loads and candidate state unchanged.
  - `panels/event-panel.tsx`: delete the now-unused `EventPanel` wrapper.
  - Run `pnpm --dir frontend typecheck` and `pnpm --dir frontend lint`; fix only errors this change introduced.
  - Commit: `Wire editor into floating shell`.
  - _Requirements: 1.1, 1.2, 1.3, 1.4, 3.6, 4.2, 5.5, 9.1, 9.2, 9.3, 9.4, 9.5, 9.6_

- [ ] 9. Update and add tests
  - Skills: ponytail, pnpm.
  - [ ] 9.1 Stub matchMedia in the test setup
    - `frontend/vitest.setup.ts`: add a `window.matchMedia ??=` stub that reports `matches: true` for the reduced-motion query, with no-op `addEventListener`/`removeEventListener`, so `CountUp` renders final values in every test by default.
    - Commit: `Stub matchMedia for reduced motion in tests`.
    - _Requirements: 11.10, 12.6_

  - [ ] 9.2 Update top-bar tests for the floating chrome
    - `panels/top-bar.test.tsx`: update only changed selectors and assertions. Cover the pill text, mono revision and "—" placeholder, the Live_Dot label, dot class, `data-connection` and ping for each of the 3 statuses, exactly one Run button calling `onRun`, and the message area showing the request error and every validation item. Move the vitals tests to `recovery-card.test.tsx` (task 9.10) and the demo tests to `command-palette.test.tsx` (task 9.4).
    - Commit: `Update top bar tests for floating chrome`.
    - _Requirements: 2.1, 2.2, 2.3, 2.4, 2.5, 4.1, 4.2, 8.1, 8.2, 8.4, 12.3, 12.4_

  - [ ] 9.3 Update event-panel, canvas and theme tests
    - `panels/event-panel.test.tsx`: render `EventLog` and `RunComparison` directly; assertions unchanged.
    - `canvas/canvas.test.ts`: replace `expect(a.animated).toBe(true)` with `expect(a.data?.route).toBe("healthy")`.
    - `lib/theme.test.ts`: add `--primary: theme.accent` to the mirror map. The existing mirror and contrast loops cover **Property 7: Theme tokens are mirrored and readable**.
    - Commit: `Update existing tests for exported panels, routes and accent`.
    - _Requirements: 5.7, 10.3, 10.4, 11.2, 12.3, 12.4_

  - [ ] 9.4 Add command palette example tests
    - Create `panels/command-palette.test.tsx`: Actions opens with the input focused; ⌘K and Ctrl+K each toggle; Escape and backdrop close; all five actions and four "Add" entries listed; typing filters; Run demo and Reset demo call their handlers and close (moved from top-bar tests); ArrowDown then Enter invokes the second action; "Add Combiner" calls `onAddNode("Combiner")`.
    - Commit: `Add command palette tests`.
    - _Requirements: 3.1, 3.2, 3.3, 3.4, 3.5, 3.6, 3.8, 9.3, 12.5_

  - [ ]* 9.5 Write property test for palette filtering
    - **Property 1: Palette filter is a case-insensitive substring match**
    - Seeded inline `mulberry32`, at least 100 iterations, tag comment `// Feature: canvas-first-redesign, Property 1: …`, in `panels/command-palette.test.tsx`.
    - **Validates: Requirements 3.5**

  - [ ]* 9.6 Write property test for highlight movement
    - **Property 3: Highlight stays inside the match list**
    - Random `n` in 0–20, random start, 0–30 random ±1 moves checked against a clamp model, in `panels/command-palette.test.tsx`.
    - **Validates: Requirements 3.8**

  - [ ]* 9.7 Write property test for palette and Run button availability
    - **Property 2: Palette and Run button availability follow the Top_Bar rules**
    - Exhaustive 16 combinations of `pending`, `demoRunning`, `activeRevisionId`, `lastWorkingRevisionId`; disabled entries never call their spy, in `panels/top-bar.test.tsx`.
    - **Validates: Requirements 3.7, 4.3**

  - [ ]* 9.8 Write property test for the message area
    - **Property 5: Message area shows every error**
    - 0–5 random `ValidationError`/`SchemaViolation` items plus an optional request error, all inside one `role="alert"`, none when empty, in `panels/top-bar.test.tsx`.
    - **Validates: Requirements 8.1, 8.2, 8.4**

  - [ ] 9.9 Add Inspector card tests
    - Create `editor-inspector.test.tsx` next to `editor.tsx`: nothing renders with no selection; the card and Inspector render after `selectNode`; Organ_Nodes show the Failure, Transplant and Reconstruct controls; the close button clears `selectedNodeId`; the card has `overflow-y-auto`.
    - Commit: `Add inspector card tests`.
    - _Requirements: 6.1, 6.2, 6.3, 6.4, 6.5, 9.5, 12.5_

  - [ ] 9.10 Add Recovery card tests, including motion
    - Skills: ponytail, pnpm, vercel-react-best-practices.
    - Create `panels/recovery-card.test.tsx`: Details expands and collapses with `aria-expanded`; the expanded view shows comparison rows, majority baseline and beats-majority badge; every Vital_Signs field or "—" placeholders (vitals tests moved from top-bar).
    - Motion: with the default stub, metrics and delta show final text on first render and a `requestAnimationFrame` spy is never called; with the stub overridden to `matches: false`, a stage metric first shows `0.000` and `waitFor` sees the final value; each ran stage has a full-width `.l-grow` fill with `animation-delay` `i * 150ms`, only the latest ran stage's fill has `bg-primary`, and a stage not run has no fill.
    - Commit: `Add recovery card tests`.
    - _Requirements: 7.4, 7.5, 7.6, 7.7, 7.8, 7.9, 11.8, 11.9, 11.10, 12.3, 12.5_

  - [ ]* 9.11 Write property test for the recovery summary
    - **Property 4: Recovery summary matches the comparison**
    - `null` or rows over a random stage subset with random metric or `null` in random order, plus a render check for the empty state, in `panels/recovery-card.test.tsx`.
    - **Validates: Requirements 7.1, 7.2, 7.3**

  - [ ] 9.12 Add AppShell tests
    - Skills: ponytail, pnpm, react-flow.
    - Create `layout/app-shell.test.tsx` inside `ReactFlowProvider`: canvas region `absolute inset-0`; floating regions present; library and history absent until toggled and mutually exclusive; each toolbar button has an aria-label; Fit view calls a mocked `fitView` (`vi.mock("@xyflow/react", …)` spreading the real module).
    - Commit: `Add app shell tests`.
    - _Requirements: 1.1, 1.2, 1.3, 5.1, 5.2, 5.3, 5.8_

  - [ ]* 9.13 Write flow edge render tests
    - Skills: ponytail, pnpm, react-flow.
    - `canvas/canvas-components.test.tsx`: a rendered healthy `flow` edge contains `circle.motion-reduce\:hidden`; a failed edge has `.edge-march` and keeps its label and aria-label.
    - _Requirements: 11.2, 11.3, 11.4, 11.7_

  - [ ]* 9.14 Write property test for edge styling
    - Skills: ponytail, pnpm, react-flow.
    - **Property 6: Edge styling encodes the route and keeps existing semantics**
    - Random edges over a node pool, random `NodeState` per node (including absent), random highlighted subset, in `canvas/canvas.test.ts`.
    - **Validates: Requirements 11.2, 11.3, 11.4**

  - [ ] 9.15 Update Playwright selectors
    - Skills: ponytail, webapp-testing, react-flow.
    - `frontend/e2e/editor.spec.ts`: read the revision from the Identity_Pill instead of "Active revision", open the Library_Popover (Add node) before dragging node kinds, and submit through the Command_Palette. Needs the backend; not part of `pnpm --dir frontend test`, so run it only if the backend is up and say so in the PR body.
    - Commit: `Update e2e selectors for floating chrome`.
    - _Requirements: 12.3_

- [ ] 10. Final checkpoint: ensure all tests pass
  - Skills: pnpm, webapp-testing.
  - Run `pnpm --dir frontend test`, `pnpm --dir frontend lint` and `pnpm --dir frontend typecheck`; all must pass. Lint must report no `react-hooks/set-state-in-effect` error.
  - Smoke checks: `frontend/src/app/prototype` does not exist; `git diff main -- frontend/package.json frontend/pnpm-lock.yaml` is empty; `globals.css` contains the reduced-motion kill switch and `l-grow`.
  - Give the user this manual browser checklist (`pnpm --dir frontend dev`, motion on, then devtools Rendering → "prefers-reduced-motion: reduce"):
    - Motion on: Live_Dot pings; non-healthy Status_Dots pulse; healthy edges show a travelling dot; failed and degraded edges march; nodes enter staggered after a revision load; popovers, Inspector card, Recovery details and palette fade and slide in; Recovery metrics count up from 0; stage bars fill left to right, 150 ms apart.
    - Reduced motion (reload): none of the above animate; Recovery metrics show final values on first paint with no visible count; stage bars appear at full width immediately; travelling dots are hidden.
    - Tooltips and the palette use the near-black colors.
  - Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 11.7, 11.10, 12.1, 12.2, 12.6_

- [ ] 11. Open the pull request
  - Skills: pnpm (re-running checkpoint commands after a rebase).
  - Run `git status` and `git diff`; confirm every change is committed and `.kiro/specs/dovetail-mvp/tasks.meta.json` is still untracked and unstaged.
  - Run `git pull --rebase origin main`, re-run the checkpoint commands if the rebase pulled changes, then `git push -u origin feature/canvas-first-redesign`.
  - `gh pr create --base main --head feature/canvas-first-redesign` with a title such as `Redesign editor as canvas-first floating UI` and a body listing the changes, the no-new-dependencies check, the test results and the manual checklist.
  - Ask the user to review and approve the PR. After the user merges it: delete the branch locally and on the remote, `git checkout main`, and `git pull --rebase`.
  - _Requirements: 12.1, 12.2, 12.6_

## Notes

- Tasks marked with `*` are optional and can be skipped for a faster MVP. The example tests in 9.2–9.4, 9.9, 9.10 and 9.12 are not optional because Requirement 12.5 requires them, and 9.2, 9.3 and 9.15 fix tests the redesign breaks (Requirement 12.3).
- Tests are grouped after wiring, per the requested order, so intermediate commits on the feature branch may have failing tests. `main` never receives a broken state because the PR opens only after task 10 passes.
- No property-testing library is installed and none may be added; property tests use plain Vitest loops with an inline seeded `mulberry32`.
- Tasks in the same wave touch different files. Each stages only its own files by name; if two commits race on `.git/index.lock`, retry the commit.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1"] },
    { "id": 1, "tasks": ["2"] },
    { "id": 2, "tasks": ["3.1", "3.2"] },
    { "id": 3, "tasks": ["3.3"] },
    { "id": 4, "tasks": ["4.1"] },
    { "id": 5, "tasks": ["4.2"] },
    { "id": 6, "tasks": ["5.1", "5.2"] },
    { "id": 7, "tasks": ["6"] },
    { "id": 8, "tasks": ["7"] },
    { "id": 9, "tasks": ["8"] },
    { "id": 10, "tasks": ["9.1"] },
    { "id": 11, "tasks": ["9.2", "9.3", "9.4", "9.9", "9.10", "9.12", "9.13", "9.15"] },
    { "id": 12, "tasks": ["9.5", "9.7", "9.11", "9.14"] },
    { "id": 13, "tasks": ["9.6", "9.8"] },
    { "id": 14, "tasks": ["10"] },
    { "id": 15, "tasks": ["11"] }
  ]
}
```
