# Bugfix Requirements Document

## Introduction

The Recovery card (the floating card in the canvas-first editor) shows overlapping and clipped text when expanded at its narrow width (about 700px of viewport). A completed run (baseline 0.932, degraded 0.929, transplanted 0.930, reconstructed 0.930) reproduces it. The reconstruction metric labels collide, the bar chart's reference-line label collides with the "baseline" axis label, the vital signs row is cramped with cut-off values, and the sparkline fills only part of the card width. Users cannot read the metrics that summarize a run.

## Bug Analysis

### Current Behavior (Defect)

1.1 WHEN the Run comparison section renders reconstruction metrics in a narrow card THEN the system shows raw snake_case keys ("Majority_Prediction_Agreement", "Gap_Recovery") that neither wrap nor truncate, so the long label overlaps the neighbouring "Gap_Recovery" label

1.2 WHEN the Run comparison bar chart renders with a majority-class baseline THEN the system places the "Majority 0.058" reference-line label at the top right of the line, where it overlaps the "baseline" y-axis category label

1.3 WHEN the vital signs row renders five fields in a single non-wrapping row in the narrow card THEN the system crowds the labels together and cuts off or hides the values

1.4 WHEN the card shows the stage sparkline THEN the system draws it at a fixed 296px width, so it fills only part of the card (about 60% when expanded) and leaves an empty gap beside it

### Expected Behavior (Correct)

2.1 WHEN the Run comparison section renders reconstruction metrics in a narrow card THEN the system SHALL show readable labels (for example "Majority prediction agreement" and "Gap recovery") that wrap or truncate cleanly, so no label overlaps another

2.2 WHEN the Run comparison bar chart renders with a majority-class baseline THEN the system SHALL place the reference-line label so it does not overlap the y-axis category labels or the bars' value labels

2.3 WHEN the vital signs render in the narrow card THEN the system SHALL lay the fields out so that every label and value is fully visible, wrapping onto additional rows or truncating with the full text available, with no overlap or clipping

2.4 WHEN the card shows the stage sparkline THEN the system SHALL size it to the full inner width of the card, in both the collapsed and expanded states

### Unchanged Behavior (Regression Prevention)

3.1 WHEN the metric values are present THEN the system SHALL CONTINUE TO display the same values with the same formatting ("n/a" for missing values, "undefined" for an undefined gap recovery, the Meets threshold / Below threshold badge)

3.2 WHEN the card is collapsed or no comparison exists THEN the system SHALL CONTINUE TO show the delta vs baseline, the four stage tiles with count-up values, and the empty-state message as before

3.3 WHEN the user toggles Details THEN the system SHALL CONTINUE TO expand and collapse the details region with the existing aria-expanded and aria-controls wiring

3.4 WHEN the Run comparison panel is rendered outside the Recovery card (for example in the event panel) THEN the system SHALL CONTINUE TO show the stage table, majority-class baseline description, and bar chart with all values legible

3.5 WHEN the card renders in jsdom or without layout measurement THEN the system SHALL CONTINUE TO render the charts using fixed width and height without errors

## Bug Condition

```pascal
FUNCTION isBugCondition(X)
  INPUT: X of type RecoveryCardRender  // { expanded: boolean, cardWidthPx: number, comparison: Comparison }
  OUTPUT: boolean

  RETURN X.expanded = true AND X.cardWidthPx <= 480
         AND (X.comparison.majority_prediction_agreement IS NOT NULL
              OR X.comparison.gap_recovery IS NOT NULL
              OR X.comparison.majority_class_baseline IS NOT NULL)
END FUNCTION

// Property: Fix Checking
FOR ALL X WHERE isBugCondition(X) DO
  result ← render'(X)
  ASSERT no_text_overlap(result) AND no_clipped_values(result)
         AND sparkline_width(result) = card_inner_width(result)
END FOR

// Property: Preservation Checking
FOR ALL X WHERE NOT isBugCondition(X) DO
  ASSERT render(X) = render'(X)
END FOR
```
