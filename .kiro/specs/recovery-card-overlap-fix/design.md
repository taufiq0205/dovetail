# Recovery Card Overlap Fix Bugfix Design

## Overview

The expanded Recovery card (480px wide) shows overlapping or clipped text in four places: the reconstruction metric labels, the bar chart's reference-line label, the vital signs row, and the sparkline width. The cause is layout and sizing in two files: `frontend/src/components/panels/recovery-card.tsx` and `frontend/src/components/panels/event-panel.tsx`. The fix is small and local: readable wrapping labels, a reference-line label placed above the plot, a wrapping vital signs grid, and a responsive sparkline. No data, store, or backend changes.

## Glossary

- **Bug_Condition (C)**: The card is expanded at a width of 480px or less and the comparison has at least one of `majority_prediction_agreement`, `gap_recovery`, or `majority_class_baseline`.
- **Property (P)**: No text overlaps or is clipped, and the sparkline spans the card's inner width.
- **Preservation**: Displayed values and formatting, collapsed-card content, Details toggle wiring, the standalone Run comparison panel, and fixed-size chart rendering in jsdom.
- **ReconstructionMetrics**: Component in `event-panel.tsx` that renders Agreement, Majority_Prediction_Agreement, and Gap_Recovery in a 3-column grid.
- **RunComparison**: Component in `event-panel.tsx` with the stage table, reconstruction metrics, and the vertical `BarChart` with a `ReferenceLine`. Used in both the event panel and the Recovery card.
- **VitalSignsList**: Component in `recovery-card.tsx` rendering five `Field`s in a single `flex` row.
- **Sparkline**: The `AreaChart` in `RecoveryCard`, hard-coded to `width={296}`.

## Bug Details

### Bug Condition

The bug appears when the card is expanded at 480px or less and reconstruction or majority metrics exist. `ReconstructionMetrics` renders raw snake_case keys in an equal 3-column grid, so the long key cannot fit. The `ReferenceLine` label uses `position: "insideTopRight"` near the low majority value, so it lands on the y-axis category area. `VitalSignsList` uses a non-wrapping `flex` row with five fields. The sparkline has a fixed width.

**Formal Specification:**
```
FUNCTION isBugCondition(input)
  INPUT: input of type RecoveryCardRender { expanded, cardWidthPx, comparison }
  OUTPUT: boolean

  RETURN input.expanded = true
         AND input.cardWidthPx <= 480
         AND (input.comparison.majority_prediction_agreement IS NOT NULL
              OR input.comparison.gap_recovery IS NOT NULL
              OR input.comparison.majority_class_baseline IS NOT NULL)
END FUNCTION
```

### Examples

- Run with baseline 0.932, degraded 0.929, transplanted 0.930, reconstructed 0.930: "Majority_Prediction_Agreement" runs into "Gap_Recovery". Expected: "Majority prediction agreement" wraps inside its own column.
- Majority baseline 0.058: the "Majority 0.058" label sits over the "baseline" y-axis label. Expected: the label sits above the plot area, clear of axis labels and value labels.
- Five vital signs in one row: "Primary metric (majority 0.058)" crowds neighbours and values are cut off. Expected: fields wrap onto rows, each fully visible.
- Collapsed card: the sparkline is 296px in a 320px-wide card with 12px padding (296px inner), so it fits. Expanded (456px inner), it fills about 65%. Expected: full inner width in both states.
- Edge: `gap_recovery_undefined` true shows "undefined" and the explanatory sentence, unchanged except the label wording.

## Expected Behavior

### Preservation Requirements

**Unchanged Behaviors:**
- Metric values and formatting: "n/a" for missing, "undefined" for undefined gap recovery, Meets/Below threshold badge.
- Collapsed card: delta vs baseline, four stage tiles with count-up, empty-state message.
- Details toggle with `aria-expanded` and `aria-controls="recovery-details"`.
- `RunComparison` in the event panel: stage table, majority-class description, bar chart legible.
- Charts render with fixed width and height in jsdom with no errors.

**Scope:**
Inputs outside the bug condition (collapsed card, or no reconstruction or majority metrics) render identically. Layout-only class changes apply to shared components, so the event panel gets the same readable labels, which is intended.

## Hypothesized Root Cause

1. **Raw keys as labels**: `ReconstructionMetrics` uses the API key text as `dt` content in `grid-cols-3`; an unbroken 29-character string cannot wrap at underscores and overflows into the next cell.
2. **Reference-line label position**: `insideTopRight` anchors to the right of the line at the top of the plot. The y-axis is 96px wide and the majority value is near 0, so the label starts inside or beside the axis category text and the first bar's value label.
3. **Non-wrapping vitals row**: `flex items-center gap-4` with five `Field`s has no `flex-wrap`; `truncate` on `dd` then cuts the values.
4. **Fixed sparkline width**: `width={296}` was sized for the collapsed card only. `ResponsiveContainer` is avoided because the code needs fixed sizing in jsdom (requirement 3.5).

## Correctness Properties

Property 1: Bug Condition - Recovery card text is readable and the sparkline fills the card

_For any_ render where the bug condition holds (isBugCondition returns true), the fixed components SHALL show reconstruction labels in readable wrapping form ("Majority prediction agreement", "Gap recovery"), place the reference-line label outside the y-axis label and value-label regions, lay out all five vital signs with every label and value fully visible, and render the sparkline at the full inner width of the card.

**Validates: Requirements 2.1, 2.2, 2.3, 2.4**

Property 2: Preservation - Values, structure, and non-buggy renders are unchanged

_For any_ render where the bug condition does NOT hold (isBugCondition returns false), the fixed components SHALL produce the same output as the original, and for all renders SHALL keep the same metric values and formatting, Details toggle wiring, and fixed-size chart rendering without layout measurement.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4, 3.5**

## Fix Implementation

### Changes Required

**File**: `frontend/src/components/panels/event-panel.tsx`

**Function**: `ReconstructionMetrics`
1. **Readable labels**: Rename `dt` text to "Agreement", "Majority prediction agreement", "Gap recovery". Add `break-words` so long labels wrap. Change the grid to `grid-cols-2 sm:grid-cols-3`-style flexible columns (`grid-cols-[repeat(auto-fit,minmax(8rem,1fr))]`) so columns never get narrower than a label can wrap in.
2. **Explanatory sentence**: Change "Gap_Recovery is undefined" to "Gap recovery is undefined" and use `col-span-full`.

**Function**: `RunComparison`
3. **Reference-line label**: Set `position: "top"` and raise the chart `margin.top` to about 20 so the label sits above the plot area and cannot touch y-axis or bar value labels. Keep `CHART_WIDTH`/`CHART_HEIGHT` fixed (adjust height slightly for the added margin).

**File**: `frontend/src/components/panels/recovery-card.tsx`

**Function**: `VitalSignsList`
4. **Wrapping layout**: Replace `flex items-center gap-4` with `grid grid-cols-2 gap-x-4 gap-y-2`. Let `Field` wrap its `dd` text (`break-words` instead of `truncate`) and add `title={value}` for the full text.

**Function**: `RecoveryCard`
5. **Sparkline width**: Add a small `useInnerWidth` approach: measure the sparkline wrapper with a `ref` and `ResizeObserver` (guarded when `ResizeObserver` is undefined), falling back to the card's nominal inner width (296 collapsed, 456 expanded) when unmeasured. Pass the result as `width`. This keeps fixed numeric width in jsdom (3.5).

**Tests**: Update `event-panel.test.tsx` text queries from `Majority_Prediction_Agreement` / `Gap_Recovery` to the new labels.

## Testing Strategy

### Validation Approach

First surface the bug on unfixed code, then verify the fix and preservation. jsdom has no layout, so overlap is asserted through structure (label text, wrap/grid classes, chart props) and the final visual result is checked manually at 480px.

### Exploratory Bug Condition Checking

**Goal**: Confirm the root causes before fixing.

**Test Plan**: Render `RecoveryCard` expanded with the example run and assert on label text, vital signs container classes, sparkline width, and the reference-line label position. Run on UNFIXED code.

**Test Cases**:
1. **Label text**: Expect "Majority prediction agreement" and "Gap recovery" (fails on unfixed code, which shows the raw keys).
2. **Vital signs wrap**: Expect the `Vital signs` list not to be a single non-wrapping flex row (fails on unfixed code).
3. **Sparkline width**: Expect the sparkline SVG width to equal the measured inner width when expanded (fails; always 296).
4. **Reference label**: Expect the label not to use `insideTopRight` (fails on unfixed code).

**Expected Counterexamples**:
- Raw snake_case keys in the DOM, a single-row flex vitals list, and a 296px sparkline in the expanded card.
- Possible causes: raw API keys used as labels, missing `flex-wrap`, hard-coded chart width, inside-plot label position.

### Fix Checking

**Goal**: For all inputs where the bug condition holds, the fixed code gives the expected behavior.

**Pseudocode:**
```
FOR ALL input WHERE isBugCondition(input) DO
  result := render_fixed(input)
  ASSERT readable_labels(result) AND vitals_wrap_without_clipping(result)
         AND reference_label_clear_of_axis(result)
         AND sparkline_width(result) = card_inner_width(result)
END FOR
```

### Preservation Checking

**Goal**: For all inputs where the bug condition does NOT hold, output is unchanged.

**Pseudocode:**
```
FOR ALL input WHERE NOT isBugCondition(input) DO
  ASSERT render_original(input) = render_fixed(input)
END FOR
```

**Testing Approach**: Property-based testing fits because it generates many metric combinations (null, undefined gap, thresholds) and catches formatting regressions a few hand-picked cases would miss.

**Test Plan**: Observe values and badges on UNFIXED code, then assert the same after the fix.

**Test Cases**:
1. **Value formatting**: "n/a", "undefined", and threshold badges render as before.
2. **Collapsed card**: Delta, stage tiles, and empty state unchanged.
3. **Toggle wiring**: `aria-expanded` and `aria-controls` unchanged.
4. **Event panel**: `RunComparison` standalone still shows the table, description, and chart.

### Unit Tests

- Reconstruction labels render in readable form, and the undefined-gap sentence uses the new wording.
- Vitals list shows all five labels and values, including placeholders when `vitals` is null.
- Sparkline falls back to the nominal width without `ResizeObserver`.

### Property-Based Tests

- Generate random combinations of agreement, majority agreement, gap recovery (null, number, undefined flag), and threshold; assert displayed values match the formatter.
- Generate random vital signs; assert every field's text appears in full.
- Generate random stage metric subsets; assert the chart renders without error at fixed size.

### Integration Tests

- Render the full expanded card with the example run, toggle Details, and confirm all four fixes together.
- Render `EventLog` with `RunComparison` and confirm the shared changes keep it legible.
- Manual check in the browser at about 700px viewport width for overlap and clipping.
