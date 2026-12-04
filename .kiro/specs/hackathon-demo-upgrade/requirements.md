# Requirements Document

## Introduction

This upgrade turns the completed Dovetail MVP demo into a two-minute judge walkthrough. The presenter advances the bundled Dry Bean scenario one stage at a time (Baseline, Failure, Fallback, Transplant, Reconstruction), watches the canvas reroute around the failed `logreg` organ, compares the two repairs, and inspects three held-out archive examples that show what the reconstructed student learned. An optional stretch compares a soft-label student with a hard-label student.

The existing one-click demo (`POST /demo/run`) and reset (`POST /demo/reset`) keep their current behavior. The scope is the smallest complete change to the demo runner, the comparison API, and the run comparison panel.

Rehearsal reference values, for documentation only: baseline macro-F1 0.9321, fallback 0.9290, transplant 0.9302, reconstruction 0.9300; fallback completed 2,722 of 2,722 test rows; reconstruction recovered 32.8% of the lost macro-F1 against a 70% target. The UI displays values from the current run, and these numbers appear nowhere in the UI.

Known gaps in the current implementation that these requirements close:

- `DemoRunner._reconstruction` (`backend/src/dovetail/services/demo.py:198-231`) never writes `state.reconstructions`, so `/comparison` returns a blank agreement after the one-click demo (`backend/src/dovetail/api/routers/runs.py:87-90`).
- `formatMetric` uses `toFixed(3)` (`frontend/src/components/panels/event-panel.tsx:29`).
- `DemoRunner.run` (`demo.py:86-97`) runs all stages in one call and keeps no record of the current stage.
- Reconstruction runs after the transplant, so a time to recover measured from failure injection includes transplant time for the reconstruction repair.
- Archive holdout rows and student predictions are not persisted; the holdout is reproducible from the scenario seed and the 0.2 holdout fraction through `partition_history` (`backend/src/dovetail/domain/reconstruction.py:10-23`).

## Glossary

- **Demo_Runner**: The backend service in `backend/src/dovetail/services/demo.py` that executes the demo stages over the shared application state.
- **Demo_API**: The FastAPI routes under `/demo` (`backend/src/dovetail/api/routers/demo.py`).
- **Comparison_API**: The `GET /comparison` route and any new read-only comparison routes added by this feature.
- **Run_Comparison_Panel**: The frontend panel beside the canvas that shows per-stage results (`frontend/src/components/panels/event-panel.tsx`).
- **Canvas**: The React Flow graph view (`frontend/src/components/canvas/canvas.tsx`).
- **Stage**: One of the five ordered demo steps: `baseline`, `failure`, `fallback`, `transplant`, `reconstruction`.
- **Step_State**: The record of which Stages have completed in the current step-through sequence.
- **Failed_Node**: The organ node the demo damages (`logreg`).
- **Degraded_Revision**: The graph revision active during the Fallback Stage, with the Failed_Node disabled.
- **Repair**: Either the transplant or the reconstruction applied to the Degraded_Revision.
- **Test_Rows**: The untouched labeled test split of the bundled Dry Bean scenario (2,722 rows in rehearsal).
- **Archive**: The history records written while every organ was healthy, each storing row_index, features, predicted class, probabilities, and class order.
- **Archive_Holdout**: The Archive rows that `partition_history` assigns to the holdout for the scenario seed and holdout fraction 0.2; these rows are excluded from student training.
- **Student**: The organ trained by reconstruction from the Archive training partition, registered as `student-{organ_id}`.
- **Class_Order**: The failed organ's class ordering, used for every probability vector shown.
- **Top_Probability**: The largest value in a probability vector.
- **Disagreement_Size**: Half the sum of absolute differences between the original's recorded probability vector and the Student's probability vector for one row (total variation distance).
- **Inspected_Example**: One Archive_Holdout row shown with the original's recorded probabilities and the Student's probabilities.
- **Time_To_Recover**: For one Repair, the elapsed seconds from the failure injection event to the first `run_completed` event for a non-degraded test run on that Repair's revision.
- **Gap_Recovery**: The fraction of the baseline-to-degraded macro-F1 loss regained by reconstruction.
- **Recovery_Target**: The scenario's `recovery_threshold` (0.70 in the bundled scenario).

## Requirements

### Requirement 1: Step-through endpoint

**User Story:** As a presenter, I want to advance the demo one Stage at a time, so that judges watch each change happen on the canvas.

#### Acceptance Criteria

1. WHEN the presenter sends `POST /demo/step` and no Stage has completed, THE Demo_API SHALL load the scenario, reset the demo state, and run the `baseline` Stage.
2. WHEN the presenter sends `POST /demo/step` and at least one Stage has completed, THE Demo_API SHALL run the next Stage in the order `baseline`, `failure`, `fallback`, `transplant`, `reconstruction`.
3. WHEN a Stage completes through `POST /demo/step`, THE Demo_API SHALL return the Stage name, revision_id, primary_metric, completed_predictions, and the name of the next Stage or null after `reconstruction`.
4. WHEN a Stage completes through `POST /demo/step`, THE Demo_API SHALL emit one `demo_step` event with the same Stage name, revision_id, and primary_metric as the response.
5. IF the presenter sends `POST /demo/step` after the `reconstruction` Stage has completed, THEN THE Demo_API SHALL return HTTP 409 with a detail stating that the sequence is complete and leave the application state unchanged.
6. IF a Stage acceptance check fails during `POST /demo/step`, THEN THE Demo_API SHALL return HTTP 409 with the step, measured, and threshold fields used by `POST /demo/run` and keep the Step_State at the last completed Stage.
7. WHILE a `POST /demo/step`, `POST /demo/run`, `POST /demo/reset`, or `POST /runs` request is in progress, THE Demo_API SHALL hold the shared run lock so that only one of these requests executes at a time.
8. THE Demo_API SHALL return the same response bodies from `POST /demo/run` and `POST /demo/reset` as before this feature.
9. WHEN `POST /demo/run` completes, THE Demo_Runner SHALL record all five Stages as completed in the Step_State.

### Requirement 2: Route change on the canvas

**User Story:** As a judge, I want to see the failed node and the surviving routes, so that I understand how the system kept serving predictions.

#### Acceptance Criteria

1. WHEN the `failure` Stage completes, THE Canvas SHALL draw the Failed_Node's incoming and outgoing edges dashed with a ✕ marker.
2. WHEN the `failure` Stage completes, THE Canvas SHALL draw the edges of the surviving organs solid.
3. WHEN the first non-degraded test run on a Repair revision completes, THE Canvas SHALL draw the edges of the repaired node solid and show the node as Healthy.

### Requirement 3: Stage results beside the canvas

**User Story:** As a judge, I want each Stage's macro-F1 and completed predictions next to the canvas, so that I can read the effect of each change.

#### Acceptance Criteria

1. THE Run_Comparison_Panel SHALL display every macro-F1 value with exactly four decimal places.
2. WHEN a Stage that runs a test pass completes, THE Run_Comparison_Panel SHALL display that Stage's macro-F1 and completed predictions from the current run.
3. WHILE the Degraded_Revision is active, THE Run_Comparison_Panel SHALL display completed predictions as a count out of the Test_Rows total.

### Requirement 4: Same-start repair comparison

**User Story:** As a judge, I want both repairs measured from the same broken graph on the same rows, so that the comparison is fair.

#### Acceptance Criteria

1. THE Comparison_API SHALL report, for each Repair, the revision_id of the Degraded_Revision the Repair started from.
2. THE Comparison_API SHALL report, for each Repair, the number of Test_Rows that Repair's test run evaluated.
3. THE Run_Comparison_Panel SHALL display the starting revision_id and evaluated row count for each Repair side by side.
4. WHILE the reconstruction Stage trains and evaluates the Student, THE Demo_Runner SHALL keep the failed organ's artifact unavailable.

### Requirement 5: Reconstruction metrics after the one-click and step-through demos

**User Story:** As a presenter, I want agreement numbers to appear after either demo path, so that the comparison panel is never blank.

#### Acceptance Criteria

1. WHEN the `reconstruction` Stage completes through `POST /demo/run` or `POST /demo/step`, THE Demo_Runner SHALL store the reconstruction outcome so that `GET /comparison` returns non-null `agreement` and `majority_prediction_agreement` values.
2. THE Comparison_API SHALL compute agreement on the Archive_Holdout only.

### Requirement 6: Time to recover

**User Story:** As a judge, I want to know how long each repair took to restore service, so that I can compare speed as well as accuracy.

#### Acceptance Criteria

1. WHEN a Repair's first non-degraded test run completes, THE Comparison_API SHALL report that Repair's Time_To_Recover in seconds.
2. THE Comparison_API SHALL report, with each Time_To_Recover, the timestamp of the failure injection event and the timestamp of the ending `run_completed` event.
3. THE Run_Comparison_Panel SHALL label each Time_To_Recover with its start event and end event.
4. WHERE the reconstruction Repair runs after the transplant Repair, THE Run_Comparison_Panel SHALL label the reconstruction Time_To_Recover as including the transplant Stage duration.

### Requirement 7: Held-out example inspection

**User Story:** As a judge, I want to compare the original model's archived probabilities with the student's on specific held-out rows, so that I can see what reconstruction learned and where it differs.

#### Acceptance Criteria

1. WHEN the `reconstruction` Stage has completed, THE Comparison_API SHALL return up to three Inspected_Examples drawn only from the Archive_Holdout.
2. THE Comparison_API SHALL select the confident-agreement example as the Archive_Holdout row with the highest original Top_Probability among rows where the Student's predicted class equals the recorded predicted class.
3. THE Comparison_API SHALL select the uncertain example as the Archive_Holdout row with the lowest original Top_Probability.
4. THE Comparison_API SHALL select the disagreement example as the Archive_Holdout row with the largest Disagreement_Size among rows where the Student's predicted class differs from the recorded predicted class.
5. WHEN two or more rows tie under a selection rule, THE Comparison_API SHALL select the row with the lowest row_index.
6. WHEN a row has already been selected by an earlier rule in the order confident agreement, uncertain, disagreement, THE Comparison_API SHALL select the next row under the later rule.
7. IF no Archive_Holdout row qualifies for a selection rule, THEN THE Comparison_API SHALL omit that example and report the rule as having no qualifying row.
8. THE Comparison_API SHALL return, for each Inspected_Example, the selection rule, row_index, recorded predicted class, Student predicted class, original probabilities, Student probabilities, and Class_Order.
9. THE Comparison_API SHALL express original and Student probabilities in the Class_Order.
10. THE Comparison_API SHALL return, with the Inspected_Examples, the scenario seed, the holdout fraction, the Archive_Holdout row count, and the Student organ_id and version.
11. THE Comparison_API SHALL compute Student probabilities from the Student artifact without loading the failed organ's artifact.
12. WHEN the Inspected_Examples are displayed, THE Run_Comparison_Panel SHALL show each example's selection rule, row_index, and both probability vectors per class with four decimal places.

### Requirement 8: Below-target outcome

**User Story:** As a presenter, I want a below-target reconstruction to finish as an explained result, so that the walkthrough ends cleanly.

#### Acceptance Criteria

1. WHEN the `reconstruction` Stage completes with Gap_Recovery below the Recovery_Target, THE Demo_API SHALL return HTTP 200 and mark the sequence complete.
2. WHEN Gap_Recovery is below the Recovery_Target, THE Run_Comparison_Panel SHALL display the Gap_Recovery percentage, the Recovery_Target percentage, and a "below target" label.
3. WHEN Gap_Recovery is below the Recovery_Target, THE Run_Comparison_Panel SHALL display the Student's Archive_Holdout agreement next to the "below target" label.

### Requirement 9: Reset and replay

**User Story:** As a presenter, I want to reset and replay the demo, so that I can rehearse and then run it live with identical results.

#### Acceptance Criteria

1. WHEN the presenter sends `POST /demo/reset`, THE Demo_Runner SHALL clear the Step_State so that the next `POST /demo/step` runs the `baseline` Stage.
2. WHEN the presenter replays the sequence after `POST /demo/reset` with the bundled Dry Bean scenario, THE Demo_Runner SHALL reproduce each Stage's macro-F1 to four decimal places.
3. WHEN the presenter replays the sequence after `POST /demo/reset`, THE Comparison_API SHALL return Inspected_Examples with the same row_index values as the previous run.
4. THE Demo_Runner SHALL run every Stage on CPU with local files only.

### Requirement 10: Stretch: soft versus hard student

**User Story:** As a judge, I want to compare a student trained on full probabilities with one trained on recorded labels, so that I can see the value of archiving probabilities.

#### Acceptance Criteria

1. WHERE the distillation comparison is enabled, THE Demo_Runner SHALL train a soft-label Student and a hard-label Student on the same Archive training partition.
2. WHERE the distillation comparison is enabled, THE Comparison_API SHALL report each Student's Archive_Holdout agreement and Test_Rows macro-F1 with the Student placed in the Degraded_Revision.
3. WHERE the distillation comparison is enabled, THE Run_Comparison_Panel SHALL display both Students' agreement and macro-F1 side by side with four decimal places.
