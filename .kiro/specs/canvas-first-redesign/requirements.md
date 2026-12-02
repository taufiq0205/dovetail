# Requirements Document

## Introduction

This feature redesigns the Dovetail Editor UI to match prototype variant B (`frontend/src/app/prototype/redesign/variant-b.tsx` and `shared.tsx` on local branch `prototype/ui-redesign`, commit `3fd71c4`). The Editor becomes canvas-first: the React Flow canvas fills the viewport, and every control lives in floating chrome (an identity pill, an Actions command palette, a Run button, a left toolbar, a selection-only Inspector card, and an expandable Recovery card). The visual style moves from the dark Graphite theme to a Linear-like near-black palette with Inter and restrained motion.

The redesign is presentation-only. All existing behavior is preserved, existing panel components are reused inside the new floating shells, and no new dependencies are added. Work happens on a fresh branch from `main`; the prototype route is never merged.

## Glossary

- **Editor**: The Dovetail editor page rendered by `frontend/src/components/editor.tsx`.
- **Canvas**: The React Flow graph canvas component (`frontend/src/components/canvas/canvas.tsx`).
- **Identity_Pill**: The floating top-left element showing "Dovetail", the Active_Revision id, and the Live_Dot.
- **Live_Dot**: The status dot in the Identity_Pill that reflects the Event_Stream connection status (`open`, `connecting`, `closed`).
- **Command_Palette**: The modal list of searchable actions opened from the "Actions ⌘K" button or the ⌘K / Ctrl+K shortcut.
- **Palette_Action**: One entry in the Command_Palette: a Top_Bar action (Submit graph, Run test split, Roll back, Run demo, Reset demo) or an "Add <node kind>" entry.
- **Run_Button**: The single primary button in the top-right that runs the test split.
- **Toolbar**: The floating vertical button group on the left edge holding Add node, Event history, and Fit view.
- **Library_Popover**: The popover opened by the Toolbar's Add node button, containing draggable node kinds and registered and candidate organs (reusing the existing Organ_Library behavior).
- **History_Popover**: The popover opened by the Toolbar's Event history button, reusing the existing Event_Panel event log.
- **Inspector_Card**: The floating card that shows the existing Inspector, including Failure_Controls, Transplant_Controls, and Reconstruct_Controls for Organ_Nodes.
- **Recovery_Card**: The floating bottom-right card showing a recovery sparkline and headline metrics, expandable in place.
- **Recovery_Details**: The expanded state of the Recovery_Card showing the full Run_Comparison table and the full Vital_Signs.
- **Run_Comparison**: The existing comparison data (stages, metrics, Majority_Class_Baseline, beats-majority result) returned by `getComparison()`.
- **Vital_Signs**: The existing vital signs (primary metric, mean confidence, latency, rows, peak memory).
- **Theme_Tokens**: The color tokens in `frontend/src/app/globals.css` and their mirror in `frontend/src/lib/theme.ts`.
- **Status_Dot**: The colored state indicator on a node or organ entry (healthy, degraded, failed, recovering, idle).
- **Reduced_Motion**: The user agent state where `prefers-reduced-motion: reduce` matches.
- **Active_Revision**: The graph revision currently active on the backend.
- **Last_Working_Revision**: The revision that Roll back restores.

## Requirements

### Requirement 1: Canvas-first layout

**User Story:** As a researcher, I want the canvas to fill the screen with controls floating over it, so that the graph gets the full viewport.

#### Acceptance Criteria

1. THE Editor SHALL render the Canvas at the full width and height of the viewport.
2. THE Editor SHALL render the Identity_Pill, the Actions button, the Run_Button, the Toolbar, and the Recovery_Card as floating elements layered above the Canvas.
3. THE Editor SHALL render the Organ_Library, Inspector, and Event_Panel content only inside the Library_Popover, the Inspector_Card, and the History_Popover respectively.
4. THE Editor SHALL reuse the existing Organ_Library, Inspector, Failure_Controls, Transplant_Controls, Reconstruct_Controls, and Event_Panel components inside the floating shells.
5. THE Editor SHALL be served from the existing Editor route, with no prototype route present on the redesign branch.

### Requirement 2: Identity pill and connection status

**User Story:** As a researcher, I want a compact pill showing the product, revision, and stream status, so that I know what I am looking at and whether updates are live.

#### Acceptance Criteria

1. THE Identity_Pill SHALL display the text "Dovetail", a separator, and the Active_Revision id in a monospace font.
2. WHILE no Active_Revision exists, THE Identity_Pill SHALL display the placeholder "—" in place of the revision id.
3. THE Live_Dot SHALL use a distinct color for each connection status `open`, `connecting`, and `closed`.
4. THE Live_Dot SHALL expose an accessible label stating the connection status ("Live", "Connecting", or "Disconnected, reconnecting").
5. WHILE the connection status is `open`, THE Live_Dot SHALL display a pulsing animation.

### Requirement 3: Command palette

**User Story:** As a researcher, I want every top-bar action and node addition in one searchable palette, so that I can act from the keyboard without hunting for buttons.

#### Acceptance Criteria

1. WHEN the user activates the Actions button, THE Command_Palette SHALL open with focus in its search input.
2. WHEN the user presses ⌘K or Ctrl+K, THE Command_Palette SHALL toggle between open and closed.
3. WHEN the user presses Escape or clicks the backdrop, THE Command_Palette SHALL close.
4. THE Command_Palette SHALL list Palette_Actions for Submit graph, Run test split, Roll back, Run demo, Reset demo, and one "Add <node kind>" entry per node kind in the node library.
5. WHEN the user types in the search input, THE Command_Palette SHALL show only Palette_Actions whose label contains the typed text, ignoring case.
6. WHEN the user selects a Palette_Action, THE Command_Palette SHALL invoke the same handler as the corresponding existing Top_Bar action or node-addition path, then close.
7. WHILE a Palette_Action is unavailable under the existing Top_Bar rules (request pending, demo running, or no Last_Working_Revision for Roll back), THE Command_Palette SHALL render that Palette_Action as disabled.
8. WHEN the Command_Palette is open, THE Command_Palette SHALL support moving the highlighted Palette_Action with the Up and Down arrow keys and invoking the highlighted Palette_Action with Enter.

### Requirement 4: Run button

**User Story:** As a researcher, I want one obvious Run button, so that the main action is always one click away.

#### Acceptance Criteria

1. THE Editor SHALL render exactly one primary-styled Run_Button in the top-right floating group.
2. WHEN the user activates the Run_Button, THE Editor SHALL run the test split and refresh the Run_Comparison, using the existing run handler.
3. WHILE a request is pending, THE Run_Button SHALL be disabled.

### Requirement 5: Left toolbar, library, and history

**User Story:** As a researcher, I want node creation and event history behind a small toolbar, so that the canvas stays clear until I need them.

#### Acceptance Criteria

1. THE Toolbar SHALL contain an Add node button, an Event history button, and a Fit view button, each with an accessible label and a tooltip rendered through the existing `ui/tooltip` component.
2. WHEN the user activates the Add node button, THE Editor SHALL toggle the Library_Popover and close the History_Popover.
3. WHEN the user activates the Event history button, THE Editor SHALL toggle the History_Popover and close the Library_Popover.
4. THE Library_Popover SHALL list draggable node kinds and the registered and candidate organs, each with its Status_Dot and version.
5. WHEN the user drags a node kind or organ from the Library_Popover and drops the item on the Canvas, THE Canvas SHALL add the node using the existing drag-and-drop behavior.
6. WHEN the user selects a candidate organ in the Library_Popover, THE Editor SHALL set the selected transplant candidate using the existing candidate selection behavior.
7. THE History_Popover SHALL display the event log with the content the existing Event_Panel shows for each event.
8. WHEN the user activates the Fit view button, THE Canvas SHALL fit all nodes into the viewport.

### Requirement 6: Inspector card

**User Story:** As a researcher, I want node details to appear only when I select a node, so that the canvas is uncluttered otherwise.

#### Acceptance Criteria

1. WHILE no node is selected, THE Editor SHALL hide the Inspector_Card.
2. WHEN the user selects a node, THE Editor SHALL show the Inspector_Card containing the existing Inspector for that node.
3. WHERE the selected node is an Organ_Node, THE Inspector_Card SHALL contain the Failure_Controls, Transplant_Controls, and Reconstruct_Controls.
4. WHEN the user activates the Inspector_Card close button, THE Editor SHALL clear the node selection.
5. WHILE the Inspector_Card content exceeds the available viewport height, THE Inspector_Card SHALL scroll its content within the card.

### Requirement 7: Recovery card

**User Story:** As a researcher, I want recovery progress always visible and the full comparison one click away, so that I can judge recovery without leaving the canvas.

#### Acceptance Criteria

1. THE Recovery_Card SHALL display a sparkline of the Run_Comparison stage metrics and the headline metric for each Run_Comparison stage.
2. THE Recovery_Card SHALL display the difference between the latest stage metric and the baseline stage metric.
3. WHILE no Run_Comparison exists, THE Recovery_Card SHALL display an empty-state message instead of the sparkline and stage metrics.
4. WHEN the user activates the Recovery_Card "Details" control, THE Recovery_Card SHALL expand in place to show the Recovery_Details.
5. THE Recovery_Details SHALL show the full Run_Comparison table, including the Majority_Class_Baseline and the beats-majority badge.
6. THE Recovery_Details SHALL show the full Vital_Signs: primary metric, mean confidence, latency, rows, and peak memory.
7. WHILE Vital_Signs are absent, THE Recovery_Details SHALL display the placeholder "—" for each Vital_Signs value.
8. WHEN the user activates the "Details" control while the Recovery_Details are shown, THE Recovery_Card SHALL collapse to the compact view.
9. THE "Details" control SHALL expose its expanded state through `aria-expanded`.

### Requirement 8: Feedback and errors

**User Story:** As a researcher, I want validation errors, request errors, and connection refusals to stay visible in the new layout, so that I never miss why an action failed.

#### Acceptance Criteria

1. IF graph validation returns errors, THEN THE Editor SHALL display each validation error and schema violation in a floating message area visible above the Canvas.
2. IF a request fails, THEN THE Editor SHALL display the request error message in the floating message area.
3. IF the Canvas refuses a connection, THEN THE Canvas SHALL display the existing connection-refusal message.
4. THE floating message area SHALL announce new messages to assistive technology through a live region.

### Requirement 9: Behavior preservation

**User Story:** As a researcher, I want every existing workflow to keep working, so that the redesign changes the look and not the product.

#### Acceptance Criteria

1. WHEN the user invokes Submit graph, THE Editor SHALL submit the graph and activate the resulting revision on success.
2. WHEN the user invokes Roll back, THE Editor SHALL restore the Last_Working_Revision and load the revision onto the Canvas.
3. WHEN the user invokes Run demo or Reset demo, THE Editor SHALL run or reset the demo and load the resulting Active_Revision and Run_Comparison.
4. WHEN a failure injection event arrives on the Event_Stream, THE Editor SHALL refetch the organ list.
5. THE Editor SHALL keep the existing failure injection, transplant candidate training and selection, and reconstruct flows reachable from the Inspector_Card.
6. THE Editor SHALL keep applying Event_Stream updates to the Canvas, the History_Popover, and the Recovery_Card.

### Requirement 10: Visual theme

**User Story:** As a researcher, I want a calm near-black interface, so that the graph and its states stand out.

#### Acceptance Criteria

1. THE Editor SHALL render text in the Inter font, with the existing monospace stack retained for ids, metrics, and port labels.
2. THE Theme_Tokens SHALL define a near-black palette that replaces the dark Graphite theme values.
3. THE Theme_Tokens in `globals.css` SHALL hold the same values as the tokens exported from `src/lib/theme.ts`.
4. THE Theme_Tokens SHALL give body text and muted text a contrast ratio of at least 4.5:1 against the background and panel colors, as checked by the existing theme contrast test.

### Requirement 11: Motion

**User Story:** As a researcher, I want subtle motion that shows state and flow, so that changes are noticeable without being distracting.

#### Acceptance Criteria

1. WHILE a node's state is degraded, failed, or recovering, THE Status_Dot SHALL display a pulsing animation.
2. WHILE a route is healthy, THE Canvas SHALL animate a dot travelling along the edge.
3. WHILE a route is failed or degraded, THE Canvas SHALL render the edge dashed with a marching animation.
4. THE Canvas SHALL keep the existing failed-edge and highlighted-edge semantics (styling and data attributes) in addition to the animations.
5. WHEN a revision loads onto the Canvas, THE Canvas SHALL reveal nodes with a staggered entrance animation.
6. WHEN a popover, the Inspector_Card, the Recovery_Details, or the Command_Palette opens, THE Editor SHALL apply a fade and slide transition.
7. WHILE Reduced_Motion is active, THE Editor SHALL disable all pulsing, edge, entrance, panel, count-up, and stage-bar animations.
8. WHEN the Recovery_Card first renders its headline metrics, THE Recovery_Card SHALL count each stage metric and the baseline difference up from zero to its value.
9. WHEN the Recovery_Card first renders its stage bars, THE Recovery_Card SHALL fill each bar from empty with a staggered delay in stage order.
10. WHILE Reduced_Motion is active, THE Recovery_Card SHALL display each headline metric at its final value on first render, without counting up.

### Requirement 12: Constraints and tests

**User Story:** As the maintainer, I want the redesign to stay inside the current stack and test suite, so that the change is safe to merge.

#### Acceptance Criteria

1. THE redesign SHALL use only dependencies already listed in `frontend/package.json`.
2. THE redesign SHALL be developed on a fresh branch created from `main`, excluding the `prototype/ui-redesign` branch and its prototype route.
3. WHEN existing tests reference changed selectors or assertions, THE test suite SHALL update only those selectors and assertions.
4. THE test suite SHALL keep coverage for every behavior listed in Requirement 8 and Requirement 9.
5. THE test suite SHALL include tests for the Command_Palette open, filter, and invoke behavior, the Inspector_Card visibility, and the Recovery_Card expand and collapse behavior.
6. WHEN the frontend tests and linters run on the redesign branch, THE test suite SHALL pass.
