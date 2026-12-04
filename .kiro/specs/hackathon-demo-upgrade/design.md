# Design Document: hackathon-demo-upgrade

## Overview

The upgrade adds a step-through path beside the existing one-click demo, fills three data gaps in the backend (stored reconstruction outcome, event timestamps, per-repair start revision), adds one read-only endpoint for held-out examples, and extends the run comparison panel. No new dependency, no new storage, no change to the `/demo/run` or `/demo/reset` response bodies.

## Architecture

```mermaid
flowchart LR
  UI[TopBar: Step / Run / Reset] -->|POST /demo/step| R[demo router]
  R -->|run_lock| D[DemoRunner._advance]
  D --> S[(AppState: demo_completed, failure_injected_at, repair_started_from, reconstructions)]
  UI -->|GET /comparison| C[runs router]
  UI -->|GET /comparison/examples| E[examples route]
  E --> H[(HistoryStore)] --> P[partition_history seed, 0.2]
  E --> G[registry.load_estimator student-logreg]
  C --> S
```

## Decisions

| Topic | Decision | Why |
|---|---|---|
| Archive holdout | **Recompute**, do not persist. `GET /comparison/examples` calls `partition_history(history.read_for_organ(failed_id, failed_ver), cfg.random_seed, HOLDOUT_FRACTION)`. | `partition_history` (`domain/reconstruction.py:10-23`) is a pure function of sorted row indices and the seed. History is cleared on reset (`demo.py:110`) and written once per sequence by the `history` run in `_failure`, so the same records and seed give the same holdout. Persisting would add a table for no extra determinism. |
| Step state | New `AppState.demo_completed: list[str]`. `DemoRunner._advance()` runs `STEPS[len(demo_completed)]` and appends on success. `run()` and `step()` both call `_advance`. `reset()` clears the list **before** its early return at `demo.py:102`. | One field, one code path for both demos, so R1.9 and R9.1 fall out. |
| Run lock | `POST /demo/step` wraps its whole body in `state.run_lock`, same as `/demo/run`, `/demo/reset`, `POST /runs`. The "sequence complete" check runs inside the lock. | R1.7; avoids a race between check and run. |
| Reconstruction storage fix | In `DemoRunner._reconstruction`, right after `trainer.reconstruct(...)` returns (before the eligibility `_check`), write `s.reconstructions[f"recon-{n:04d}"] = StoredReconstruction(out, node.organ_id, node.organ_version)` and set `s.last_reconstruction_id`. Same id format as `routers/reconstruct.py:34`. | `/comparison` reads `state.reconstructions[last_reconstruction_id]` (`runs.py:87-90`); the demo never wrote it. Storing before the check keeps agreement visible even if the check fails. |
| Failure timestamp | `FailureInjector._announce` returns the event; `disable_node` returns `event.timestamp`. `_failure` stores it in `AppState.failure_injected_at`. | The `EventBus` keeps no history (`api/events.py:7-19`), so the backend cannot look the event up later. This captures the exact `injection` event timestamp. |
| Run end timestamp | New optional `RunResult.completed_at: str | None`. The executor's `send` returns the event; each `run_completed` send sets `result.completed_at = event.timestamp` (`executor.py:104` no-survivor path and `executor.py:158`). | Exact `run_completed` timestamp for both `/demo/*` and `POST /runs`; additive field. |
| Same-start record | New `AppState.repair_started_from: dict[str, str]`, keyed `transplanted` / `reconstructed`, written in `_transplant` and `_reconstruction` with `s.degraded_revision_id` at the moment each repair builds its revision. Cleared on reset. | `degraded_revision_id` can be overwritten by a later degraded `POST /runs`; recording at repair time keeps the claim honest. |
| Stretch R10 | Optional, behind env `DOVETAIL_DISTILLATION_COMPARE=1`. `ReconstructionTrainer.reconstruct(..., hard_labels=False)`; when true, the train partition is passed as `[replace(r, proba=None) for r in train]`, which sends `build_training_set` down its existing hard-label branch (`services/reconstruction.py:75-78`). | Zero change to `build_training_set`. Same partition by construction. |

## Components and Interfaces

### Backend

**`services/demo.py`**
- `StepResult` gains `completed_predictions: int | None` (None for `failure`).
- `DemoRunner.step() -> StepResult`: if `demo_completed` is empty, `_prepare()` then `reset()`; then `_advance()`. Raises `DemoSequenceComplete` when `len(demo_completed) == 5`.
- `DemoRunner.run()`: `_prepare(); reset(); return [self._advance() for _ in STEPS]`. Return value unchanged.
- `_advance()`: runs the next stage, appends its name, calls `on_step`. A `DemoCheckFailure` propagates before the append, so the step state stays at the last completed stage (R1.6).
- Pure helper `next_stage(completed: Sequence[str]) -> str | None` returns `STEPS[len(completed)]` or None.

**`api/routers/demo.py`** — `POST /demo/step`

```json
200 {"step": "fallback", "revision_id": "rev-0002", "primary_metric": 0.929,
     "completed_predictions": 2722, "next_step": "transplant"}
409 {"detail": "Demo sequence complete; POST /demo/reset to replay"}
409 {"detail": "...", "step": "...", "measured": 0.0, "threshold": 0.0}
```
The 409 check-failure body and the `demo_step` / `demo_check_failed` events reuse the code in `run_demo`; extract that into one local helper shared by both routes.

**`api/routers/runs.py`** — `GET /comparison` adds three top-level keys (existing keys unchanged):

```json
"test_rows": 2722,
"recovery_threshold": 0.7,
"repairs": [
  {"stage": "transplanted", "started_from_revision_id": "rev-0002",
   "evaluated_rows": 2722, "failure_injected_at": "…Z", "recovered_at": "…Z",
   "time_to_recover_s": 3.41, "includes_transplant": false},
  {"stage": "reconstructed", "started_from_revision_id": "rev-0002",
   "evaluated_rows": 2722, "failure_injected_at": "…Z", "recovered_at": "…Z",
   "time_to_recover_s": 9.87, "includes_transplant": true}
]
```
- `evaluated_rows` = `vital_signs.completed_predictions` of that repair's run.
- `time_to_recover_s` = `recovered_at − failure_injected_at`; null when either timestamp is missing (manual `/inject` path, see gaps).
- `includes_transplant` = the transplant run's `completed_at` precedes the reconstruction run's `completed_at`.

**`GET /comparison/examples`** (new, read-only, in `runs.py`)

1. `stored = state.reconstructions.get(state.last_reconstruction_id)`; 409 `"Reconstruction has not completed"` if missing.
2. `failed = registry.get_meta(stored.failed_organ_id, stored.failed_version)`: metadata only; `class_order = failed.class_ordering`.
3. `_, holdout = partition_history(records, cfg.random_seed, HOLDOUT_FRACTION)`.
4. `student = registry.load_estimator(stored.outcome.organ_id, stored.outcome.organ_version)`; `P = student.predict_proba(X_holdout)`. `StudentEstimator` already returns columns in `class_order` (`services/reconstruction.py:42-47`). The failed organ's artifact is never loaded.
5. Original vectors are reordered into `class_order` with each record's own `class_ordering`.
6. `select_examples(rows)` (pure, `domain/reconstruction.py`) applies the rules below.

```json
{"seed": 42, "holdout_fraction": 0.2, "holdout_rows": 545,
 "student": {"organ_id": "student-logreg", "version": 1},
 "failed": {"organ_id": "logreg", "version": 1},
 "class_order": ["BARBUNYA", "BOMBAY", "..."],
 "examples": [{"rule": "confident_agreement", "row_index": 1834,
               "recorded_class": "SEKER", "student_class": "SEKER",
               "original_proba": [0.0012, "..."], "student_proba": [0.0100, "..."]}],
 "missing_rules": []}
```

**Selection rules** (in order; a row picked by an earlier rule is skipped by later ones; ties → lowest `row_index`; argmax ties → first class in `class_order`, matching `np.argmax` in the trainer):

| Rule | Candidates | Pick |
|---|---|---|
| `confident_agreement` | student class == recorded class | max original top probability |
| `uncertain` | all holdout rows | min original top probability |
| `disagreement` | student class != recorded class | max `0.5 * Σ|orig − student|` |

A rule with no candidate goes into `missing_rules`.

### Frontend

| File | Change |
|---|---|
| `lib/api.ts`, `lib/types.ts` | `stepDemo()` (409 → `{ok:false, failure}` like `runDemo`), `getExamples()`; types `DemoStepResponse`, `Repair`, `Examples`; `Comparison` gains `test_rows`, `recovery_threshold`, `repairs`. |
| `panels/top-bar.tsx` | "Step demo" action and a five-dot stage indicator (`baseline … reconstruction`) driven by `demoCompleted` in the store. Disabled while pending or when complete. |
| `editor.tsx` | `onStepDemo`: call `stepDemo`, set `demoCompleted`, `showActive(activeRevisionId)`, `refreshComparison()`; after `reconstruction`, `getExamples()`. Reset clears `demoCompleted` and examples. |
| `panels/event-panel.tsx` | `formatMetric = v.toFixed(4)` (line 29). Predictions column shows `completed / test_rows`. New `RepairComparison` (two columns: start revision, evaluated rows, time to recover labelled "injection → run_completed"; reconstruction adds "includes transplant stage"). Below target: `32.8% of 70% target`, "below target" badge, holdout agreement beside it. New `HeldOutExamples` table: rule, row_index, one row per class with original and student probability to 4 dp. |
| `lib/store.ts` `runEventPatch` | `injection` with `payload.action === "disable_node"` → `patchStates(node_ids, "Failed", "disabled")`. Without this the canvas shows nothing at the `failure` step, because `Failed` only arrives from `HealthMonitor` during the next run. |
| `canvas/canvas.tsx` `styleEdges` | Use the failed route when **source or target** is `Failed`. Today only the source state counts (line 83), so `pre → logreg` stays solid and R2.1 fails. |

## Data Models

```python
# api/state.py, AppState additions (all cleared by DemoRunner.reset)
demo_completed: list[str] = field(default_factory=list)
failure_injected_at: str | None = None
repair_started_from: dict[str, str] = field(default_factory=dict)
distillation: dict | None = None  # stretch only: {"soft": {...}, "hard": {...}}

# domain/run.py
class RunResult(BaseModel):
    ...
    completed_at: str | None = None  # ISO-8601 of the run_completed event
```

`demo.py` will import `StoredReconstruction` from `api.state` at runtime. No cycle: `api.state` does not import `services.demo`.

## Error Handling

| Case | Response |
|---|---|
| Step after `reconstruction` | 409 "sequence complete"; state untouched (check is first thing inside the lock). |
| Stage check fails | 409 with `step`, `measured`, `threshold`; `demo_check_failed` event; `demo_completed` unchanged. |
| Gap recovery below target | 200; `meets_recovery_threshold: false`. `_reconstruction` already has no threshold check, so no backend change. |
| Examples before reconstruction | 409. |
| Student artifact missing | `ArtifactUnavailableError` → 409 with its message. |
| Missing timestamps | `time_to_recover_s: null`; the UI shows "n/a". |

## Data and Event Gaps Found

1. `DemoRunner._reconstruction` never writes `state.reconstructions` (`demo.py:198-231`), so `/comparison` agreement is null after the demo. Fixed above.
2. `EventBus` fans out and forgets (`api/events.py`); no event history exists server-side. `RunResult` has no timestamp. Fixed with `completed_at` and `failure_injected_at`.
3. The canvas marks the failed node only during the next run, and styles edges by source state only, so the incoming edge of `logreg` is never dashed. Fixed in `store.ts` and `styleEdges`.
4. `/comparison` returns neither `recovery_threshold` nor the test row total, so the UI cannot show "of 70% target" or "of 2,722". Added.
5. Holdout rows and student predictions are not stored. Recomputed on demand (decision above).
6. Each replay registers a new `student-logreg` version and a new transplant candidate version, and run ids keep counting. Row indices and metrics still match; the version number shown under provenance will differ between rehearsal and live run.
7. Manual flows (`/inject`, `/transplant`, `/reconstruct`) do not set `failure_injected_at` or `repair_started_from`; their `repairs` entries show nulls. Out of scope.
8. Between steps, a manual `POST /runs` on a degraded graph can overwrite `degraded_revision_id`. The lock serializes requests but does not stop interleaving. Presenter rule: use only Step during the walkthrough.
9. The stage indicator lives in the browser store; a page reload during the walkthrough loses it (the backend still knows). Accepted for a demo.

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system-essentially, a formal statement about what the system should do. Properties serve as the bridge between human-readable specifications and machine-verifiable correctness guarantees.*

### Property 1: Step order

For any prefix `STEPS[:k]` with `0 ≤ k ≤ 5`, `next_stage(STEPS[:k])` returns `STEPS[k]` when `k < 5` and None when `k = 5`.

**Validates: Requirements 1.2, 1.5**

### Property 2: Failed routes on the canvas

For any graph of nodes and edges and any assignment of node states, `styleEdges` marks an edge as the failed route (dashed, ✕ label) if and only if its source or target node is `Failed`, and every edge between two non-`Failed` nodes whose source is `Healthy` has no dash pattern.

**Validates: Requirements 2.1, 2.2**

### Property 3: Four-decimal metrics

For any finite number `v`, `formatMetric(v)` has exactly four digits after the decimal point and parses back to a value within 0.00005 of `v`.

**Validates: Requirements 3.1, 7.12**

### Property 4: Example selection matches the rules

For any list of holdout rows (distinct row indices, probability vectors over a shared class order, generated with ties and with all-agree and all-disagree cases), `select_examples` returns at most three examples with distinct row indices, each drawn from the input, each equal to the brute-force winner of its rule after removing earlier picks with ties broken by lowest row index, and lists exactly the rules with no candidate in `missing_rules`.

**Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 9.3**

### Property 5: Class order alignment

For any probability vector and any permutation of the failed organ's class order used as a record's `class_ordering`, aligning the vector into the failed organ's class order maps every class to the probability it had in the record.

**Validates: Requirements 7.9**

### Property 6: Recomputed holdout matches the trainer

For any set of history records with probabilities and any seed, the holdout recomputed by the examples path has the same row indices and row count as the one `ReconstructionTrainer.reconstruct` used, and the agreement of the student's argmax with the recorded class over it equals `outcome.agreement`.

**Validates: Requirements 5.2, 7.1, 7.10, 9.3**

## Testing Strategy

- **Property tests:** Hypothesis for 1, 4, 5, 6 (`backend/tests/property/`), table-driven Vitest cases for 2 and 3 (`fast-check` is not installed). 100 iterations each, tagged `Feature: hackathon-demo-upgrade, Property N: <title>`. Property 6 uses a tiny `RandomForestClassifier` on generated data to stay fast.
- **Integration (`test_api_demo.py`, bundled scenario):** five `POST /demo/step` calls return the stages in order with matching `demo_step` events; a sixth returns 409; `/comparison` then has non-null agreement, both repairs with the same `started_from_revision_id`, `evaluated_rows == test_rows`, `includes_transplant` true for reconstruction; `/comparison/examples` succeeds while `logreg` v1 is still `unavailable` and its file sits in `quarantine/`; reset then replay gives the same four metrics to 4 dp and the same example row indices; existing `/demo/run` and `/demo/reset` tests pass unchanged.
- **Edge cases:** forced check failure keeps `demo_completed`; examples before reconstruction → 409.
- **Frontend examples:** panel renders `n / 2722`, repair columns and labels, below-target text with agreement, examples table.
- **Smoke:** whole sequence runs with no network and `CUDA_VISIBLE_DEVICES=""`.

## Two-Minute Rehearsal Script

Before judges arrive: start backend and frontend, open the app, choose **Reset demo**, then press **Step** once and **Reset** again to warm caches. Rehearsal values are in brackets; read the live numbers off the screen.

| Time | Click | Say |
|---|---|---|
| 0:00 | — | "Dovetail runs a bean classifier built from three independent models, each one a swappable organ." |
| 0:10 | Step → Baseline | "All three organs vote. Macro-F1 on 2,722 untouched test rows: [0.9321]." |
| 0:25 | Step → Failure | "We damage logreg: node disabled and its model file pulled. Its routes go dashed with an ✕." |
| 0:35 | Step → Fallback | "The combiner reroutes to the two survivors. All [2,722 of 2,722] rows still get a prediction; F1 dips to [0.9290]." |
| 0:50 | Step → Transplant | "Repair one: a freshly trained donor from the same broken revision. Back to [0.9302], [time] seconds after the failure." |
| 1:05 | Step → Reconstruction | "Repair two: we never touch the lost model. A student learns from its recorded probabilities. Same start revision, same 2,722 rows: [0.9300]." |
| 1:20 | Point at badge | "It recovered [32.8%] of the gap against a 70% target, so we label it below target. On held-out archive rows it agrees with the original [xx%] of the time." |
| 1:35 | Point at examples | "Three held-out rows, chosen by fixed rules: one confident agreement, the most uncertain prediction, and the largest disagreement. Original probabilities on the left, student on the right." |
| 1:50 | Reset demo | "Reset and replay gives the same numbers and the same rows. Everything ran locally on CPU." |
