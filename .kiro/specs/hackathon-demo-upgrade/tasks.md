# Implementation Plan: hackathon-demo-upgrade

## Overview

Backend first (state, timestamps, step-through runner, comparison data), then the frontend panel and canvas, then the optional R10 stretch. Python 3 with FastAPI and pytest/Hypothesis in `backend/`; TypeScript, React, and Vitest (`pnpm test`, which runs `vitest --run`) in `frontend/`. `fast-check` is not installed, so the frontend property tests are table-driven Vitest cases. Each task lists an effort estimate for one developer who already knows the codebase.

The five handoff acceptance checks are required tasks: route change (6.10), same-start repair comparison (5.2), held-out example provenance (5.3), below-target outcome (5.4), and reset/replay (5.5). Task 5.1 verifies the unverified assumption that transplant candidate training is seeded.

## Tasks

- [x] 1. Add demo state fields and event timestamps
  - [x] 1.1 Add `AppState` fields and clear them on reset (~20 min)
    - In `backend/src/dovetail/api/state.py`, add `demo_completed: list[str]`, `failure_injected_at: str | None`, `repair_started_from: dict[str, str]`, `distillation: dict | None`
    - In `DemoRunner.reset` (`services/demo.py`), clear all four **before** the early return at line 102
    - _Requirements: 1.9, 9.1_
    - _Skills: python, fastapi-python_

  - [x] 1.2 Add `RunResult.completed_at` (~20 min)
    - Add `completed_at: str | None = None` to `RunResult` in `domain/run.py`
    - Make the executor's `send` return the event, and set `result.completed_at` from the `run_completed` event (`services/executor.py:104` and `:158`)
    - _Requirements: 6.1, 6.2_
    - _Skills: python, websocket-development_

  - [x] 1.3 Capture the failure injection timestamp (~15 min)
    - `FailureInjector._announce` returns the event; `disable_node` returns `event.timestamp`
    - `DemoRunner._failure` stores it in `state.failure_injected_at`
    - _Requirements: 6.2_
    - _Skills: python, websocket-development_

- [x] 2. Build the step-through runner and `POST /demo/step`
  - [x] 2.1 Refactor `DemoRunner` around `_advance` (~45 min)
    - Add pure `next_stage(completed) -> str | None`, `DemoSequenceComplete`, and `StepResult.completed_predictions` (None for `failure`)
    - `_advance()` runs `STEPS[len(demo_completed)]`, appends the stage only on success, then calls `on_step`; a `DemoCheckFailure` propagates before the append
    - `step()`: when `demo_completed` is empty, `_prepare()` then `reset()`; raise `DemoSequenceComplete` at five completed stages
    - `run()`: `_prepare(); reset(); return [self._advance() for _ in STEPS]`, return value unchanged
    - _Requirements: 1.1, 1.2, 1.5, 1.6, 1.9_
    - _Skills: python_

  - [ ]* 2.2 Write property test for step order (~10 min)
    - **Property 1: Step order**
    - **Validates: Requirements 1.2, 1.5**
    - File: `backend/tests/property/test_demo_step_order.py`
    - _Skills: python-testing, python-uv_

  - [x] 2.3 Record repair start revisions and store the demo reconstruction (~20 min)
    - In `_transplant` and `_reconstruction`, write `state.repair_started_from["transplanted"|"reconstructed"] = state.degraded_revision_id` when each repair builds its revision
    - In `_reconstruction`, right after `trainer.reconstruct(...)` and before the eligibility `_check`, write `state.reconstructions[f"recon-{n:04d}"] = StoredReconstruction(...)` and set `state.last_reconstruction_id` (id format from `routers/reconstruct.py:34`)
    - Confirm the failed `logreg` artifact stays quarantined through the reconstruction stage
    - _Requirements: 4.1, 4.4, 5.1_
    - _Skills: python, scikit-learn_

  - [x] 2.4 Add the `POST /demo/step` route (~40 min)
    - In `api/routers/demo.py`, extract the 409 check-failure body and the `demo_step` / `demo_check_failed` event code from `run_demo` into one local helper used by both routes
    - Hold `state.run_lock` for the whole body; run the "sequence complete" check first inside the lock and return 409 `"Demo sequence complete; POST /demo/reset to replay"`
    - Return `step`, `revision_id`, `primary_metric`, `completed_predictions`, `next_step`
    - _Requirements: 1.3, 1.4, 1.5, 1.6, 1.7, 1.8_
    - _Skills: fastapi-python, python_

  - [x] 2.5 Write integration tests for the step sequence (~40 min)
    - In `backend/tests/test_api_demo.py`: five steps return the stages in order with matching `demo_step` events; the sixth returns 409 and leaves state unchanged; a forced check failure returns 409 with `step`, `measured`, `threshold` and keeps `demo_completed`; `/demo/run` marks all five stages complete; existing `/demo/run` and `/demo/reset` tests pass unchanged
    - _Requirements: 1.1–1.9_
    - _Skills: python-testing, fastapi-python, python-uv_

- [x] 3. Extend the comparison API
  - [x] 3.1 Add `test_rows`, `recovery_threshold`, and `repairs` to `GET /comparison` (~40 min)
    - In `api/routers/runs.py`, keep existing keys; per repair report `started_from_revision_id`, `evaluated_rows` (`vital_signs.completed_predictions`), `failure_injected_at`, `recovered_at` (`completed_at`), `time_to_recover_s` (null when either timestamp is missing), `includes_transplant`
    - _Requirements: 3.3, 4.1, 4.2, 6.1, 6.2, 6.4, 8.2_
    - _Skills: fastapi-python, python_

  - [x] 3.2 Add pure `select_examples` and probability alignment helpers (~40 min)
    - In `domain/reconstruction.py`: align each record's vector into the failed organ's class order; apply `confident_agreement`, `uncertain`, `disagreement` in order, skip earlier picks, break ties by lowest `row_index`, argmax ties by first class; report rules with no candidate in `missing_rules`
    - _Requirements: 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 7.9_
    - _Skills: python, numpy_

  - [ ]* 3.3 Write property test for example selection (~30 min)
    - **Property 4: Example selection matches the rules**
    - **Validates: Requirements 7.1, 7.2, 7.3, 7.4, 7.5, 7.6, 7.7, 9.3**
    - File: `backend/tests/property/test_select_examples.py`
    - _Skills: python-testing, numpy_

  - [ ]* 3.4 Write property test for class order alignment (~15 min)
    - **Property 5: Class order alignment**
    - **Validates: Requirements 7.9**
    - File: `backend/tests/property/test_class_order_alignment.py`
    - _Skills: python-testing, numpy_

  - [x] 3.5 Add `GET /comparison/examples` (~45 min)
    - In `runs.py`: 409 when no stored reconstruction; read failed-organ metadata only via `registry.get_meta`; recompute the holdout with `partition_history(records, cfg.random_seed, HOLDOUT_FRACTION)`; score it with `registry.load_estimator` on the student only; return `seed`, `holdout_fraction`, `holdout_rows`, `student`, `failed`, `class_order`, `examples`, `missing_rules`
    - Map `ArtifactUnavailableError` for the student to 409
    - _Requirements: 5.2, 7.1, 7.8, 7.10, 7.11_
    - _Skills: fastapi-python, scikit-learn, numpy_

  - [ ]* 3.6 Write property test for the recomputed holdout (~30 min)
    - **Property 6: Recomputed holdout matches the trainer**
    - **Validates: Requirements 5.2, 7.1, 7.10, 9.3**
    - Use a tiny `RandomForestClassifier` on generated data; file `backend/tests/property/test_recomputed_holdout.py`
    - _Skills: python-testing, scikit-learn_

- [x] 4. Checkpoint - Ensure all backend tests pass
  - Ensure all tests pass, ask the user if questions arise. Run `uv run pytest` in `backend/`.
  - _Skills: python-uv, python-testing_

- [x] 5. Backend acceptance checks and replay determinism
  - [x] 5.1 Verify the transplant candidate training is seeded (~20 min)
    - Unverified design assumption: `TransplantCandidate` fitting (`services/trainer.py:73-77`) and the student forest (`services/reconstruction.py:115`) appear to pass `cfg.random_seed`, but nothing tests that replay reproduces them
    - Test in `backend/tests/test_transplant_candidate.py`: build the candidate twice on the bundled scenario into separate temp registries; assert identical feature order and identical `predict_proba` on the test rows. Repeat for the student
    - If the test fails, pass `cfg.random_seed` to every estimator and RNG on the candidate path, then rerun
    - _Requirements: 9.2_
    - _Skills: python-testing, scikit-learn, numpy_

  - [x] 5.2 Acceptance check: same-start repair comparison (~25 min)
    - New file `backend/tests/integration/test_accept_same_start.py`: after five steps, both `repairs` entries have the same `started_from_revision_id`, equal to the fallback stage's `revision_id`; `evaluated_rows == test_rows` for both; `time_to_recover_s` is a positive number for both; `includes_transplant` is true for reconstruction
    - _Requirements: 4.1, 4.2, 4.4, 6.1, 6.2, 6.4_
    - _Skills: python-testing, fastapi-python_

  - [x] 5.3 Acceptance check: held-out example provenance (~30 min)
    - New file `backend/tests/integration/test_accept_example_provenance.py`: `/comparison/examples` succeeds while `logreg` v1 is `unavailable` and its file sits in `quarantine/`; a spy on `registry.load_estimator` sees no `logreg` call; every `row_index` is in the holdout from `partition_history(seed, 0.2)` and absent from the train partition; `seed`, `holdout_fraction`, `holdout_rows`, student id/version match; each probability vector has `len(class_order)` entries; examples before reconstruction return 409
    - _Requirements: 4.4, 7.1, 7.8, 7.9, 7.10, 7.11_
    - _Skills: python-testing, fastapi-python_

  - [x] 5.4 Acceptance check: below-target outcome (~20 min)
    - New file `backend/tests/integration/test_accept_below_target.py`: the `reconstruction` step returns 200 with `next_step: null`; `/comparison` has `meets_recovery_threshold: false`, gap recovery below `recovery_threshold` (0.7), and non-null `agreement` and `majority_prediction_agreement`; the same holds after `POST /demo/run`
    - _Requirements: 5.1, 8.1_
    - _Skills: python-testing, fastapi-python_

  - [x] 5.5 Acceptance check: reset and replay (~30 min)
    - New file `backend/tests/integration/test_accept_reset_replay.py`: after a full step-through, `POST /demo/reset` makes the next step `baseline`; a replay gives the same four macro-F1 values rounded to 4 dp and the same example `row_index` values
    - Run the sequence with `CUDA_VISIBLE_DEVICES=""` and outbound sockets blocked (monkeypatch `socket.socket.connect` to raise for non-loopback hosts)
    - _Requirements: 9.1, 9.2, 9.3, 9.4_
    - _Skills: python-testing, fastapi-python, python-uv_

- [x] 6. Frontend step-through, canvas route change, and comparison panel
  - [x] 6.1 Add API client calls and types (~25 min)
    - `lib/api.ts`: `stepDemo()` (409 → `{ok:false, failure}` like `runDemo`), `getExamples()`
    - `lib/types.ts`: `DemoStepResponse`, `Repair`, `Examples`; `Comparison` gains `test_rows`, `recovery_threshold`, `repairs`
    - _Requirements: 1.3, 4.3, 7.8_
    - _Skills: typescript-advanced-types_

  - [x] 6.2 Show metrics with four decimals (~5 min)
    - `formatMetric = v.toFixed(4)` in `panels/event-panel.tsx:29`
    - _Requirements: 3.1_
    - _Skills: vercel-react-best-practices_

  - [x] 6.3 Write table-driven test for four-decimal metrics (~10 min)
    - **Property 3: Four-decimal metrics**
    - **Validates: Requirements 3.1, 7.12**
    - File: `frontend/src/components/panels/format-metric.test.ts`
    - _Skills: pnpm_

  - [x] 6.4 Mark the failed node on injection and hold step state in the store (~25 min)
    - `lib/store.ts` `runEventPatch`: `injection` with `payload.action === "disable_node"` → `patchStates(node_ids, "Failed", "disabled")`
    - Add `demoCompleted` and `examples` to the store with setters
    - _Requirements: 2.1, 2.3_
    - _Skills: react-flow, websocket-development_

  - [x] 6.5 Style failed routes by source or target (~15 min)
    - `canvas/canvas.tsx` `styleEdges`: failed route (dashed, ✕) when the source **or** target is `Failed` (today only the source counts, line 83)
    - _Requirements: 2.1, 2.2, 2.3_
    - _Skills: react-flow_

  - [x] 6.6 Write table-driven test for failed routes (~20 min)
    - **Property 2: Failed routes on the canvas**
    - **Validates: Requirements 2.1, 2.2**
    - File: `frontend/src/components/canvas/style-edges.test.ts`
    - _Skills: react-flow, pnpm_

  - [x] 6.7 Add the Step action and stage indicator to the top bar (~30 min)
    - `panels/top-bar.tsx`: "Step demo" button and five-dot indicator driven by `demoCompleted`; disabled while pending or when complete
    - _Requirements: 1.1, 1.2_
    - _Skills: vercel-react-best-practices, shadcn, tailwind-design-system_

  - [x] 6.8 Extend the run comparison panel (~60 min)
    - `panels/event-panel.tsx`: predictions as `completed / test_rows`; `RepairComparison` with start revision, evaluated rows, and time to recover labelled "injection → run_completed" ("n/a" when null), plus "includes transplant stage" on reconstruction; below-target badge showing gap recovery % of target % with holdout agreement beside it; `HeldOutExamples` table with rule, row_index, and one row per class with original and student probability to 4 dp, plus seed, holdout fraction, holdout row count, and student id/version
    - _Requirements: 3.2, 3.3, 4.3, 6.3, 6.4, 7.10, 7.12, 8.2, 8.3_
    - _Skills: vercel-react-best-practices, shadcn, tailwind-design-system_

  - [x] 6.9 Wire step and reset in the editor (~30 min)
    - `editor.tsx` `onStepDemo`: call `stepDemo`, update `demoCompleted`, `showActive(activeRevisionId)`, `refreshComparison()`; after `reconstruction`, `getExamples()`
    - Reset clears `demoCompleted` and `examples`
    - _Requirements: 1.1, 1.2, 2.3, 3.2, 9.1_
    - _Skills: vercel-react-best-practices, react-flow_

  - [x] 6.10 Acceptance check: route change (~25 min)
    - New file `frontend/src/lib/route-change.test.ts`: feed a `disable_node` injection event through `runEventPatch`, then `styleEdges` on the bundled graph; assert both `logreg` edges are dashed with ✕ and surviving edges are solid; then a healthy `logreg` state after the repair run gives solid edges
    - _Requirements: 2.1, 2.2, 2.3_
    - _Skills: react-flow, pnpm_

  - [x] 6.11 Acceptance check: panel shows same-start, below-target, and provenance (~30 min)
    - New file `frontend/src/components/panels/event-panel.test.tsx` with a fixture `Comparison` and `Examples`: renders `2722 / 2722`, both repair columns with the same start revision and labels, `32.8% of 70% target`, "below target" with agreement, and the examples table with seed, holdout rows, and 4 dp probabilities
    - _Requirements: 3.3, 4.3, 6.3, 6.4, 7.12, 8.2, 8.3_
    - _Skills: pnpm, vercel-react-best-practices_

- [x] 7. Checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise. Run `uv run pytest` in `backend/`, then `pnpm test`, `pnpm typecheck`, and `pnpm lint` in `frontend/`.
  - _Skills: python-uv, pnpm_

- [~] 8. Stretch (optional): soft-label versus hard-label student
  - [x] 8.1 Add `hard_labels` to `ReconstructionTrainer.reconstruct` (~20 min)
    - When true, pass `[replace(r, proba=None) for r in train]` so `build_training_set` takes its existing hard-label branch
    - _Requirements: 10.1_
    - _Skills: python, scikit-learn_

  - [~] 8.2 Train both students in the demo runner behind `DOVETAIL_DISTILLATION_COMPARE=1` (~45 min)
    - In `_reconstruction`, train the hard-label student on the same partition, place each student in the degraded revision, run the test split, and store agreement and macro-F1 in `state.distillation`
    - _Requirements: 10.1, 10.2_
    - _Skills: python, scikit-learn_

  - [~] 8.3 Return `distillation` from `GET /comparison` (~15 min)
    - _Requirements: 10.2_
    - _Skills: fastapi-python, python_

  - [~] 8.4 Show both students side by side in the panel (~30 min)
    - Add the type in `lib/types.ts` and a two-column block in `event-panel.tsx` with agreement and macro-F1 to 4 dp
    - _Requirements: 10.3_
    - _Skills: vercel-react-best-practices, shadcn, tailwind-design-system_

  - [~] 8.5 Write tests for the distillation comparison (~30 min)
    - `backend/tests/test_reconstruction_trainer.py`: both students use the same train row indices; integration test with the env flag set returns both entries
    - _Requirements: 10.1, 10.2_
    - _Skills: python-testing, scikit-learn_

- [~] 9. Final checkpoint - Ensure all tests pass
  - Ensure all tests pass, ask the user if questions arise.
  - _Skills: python-uv, pnpm_

## Notes

- Tasks marked with `*` are optional. All R10 stretch tasks (8.x) are optional.
- Skills: before starting a task, load each skill on its `_Skills_` line with `load_resource` (id `skill::<name>`, for example `skill::fastapi-python`). `ponytail` applies to every task, so load `skill::ponytail` too even though it is not listed per task. Parent tasks have no `_Skills_` line; use the sub-task's line.
- Effort, required tasks only: backend about 7.5 h (tasks 1–5), frontend about 4 h (task 6). Optional property tests add about 2 h; the R10 stretch adds about 2.5 h.
- Git (AGENTS.md): before task 1, create `feature/hackathon-demo-upgrade` from an up-to-date `main`. Commit each sub-task on its own with an imperative subject of 72 characters or fewer, staged by file name after `git status` and `git diff`. Run the checkpoint commands before pushing, `git pull --rebase` before push, then open a PR into `main` and ask the owner to approve. After merge, delete the branch locally and remotely and pull `main`. Do the R10 stretch on its own branch and PR.
- Replay shows new `student-logreg` and transplant candidate version numbers each run (design gap 6). Tests 5.5 and 5.3 compare metrics and row indices, not versions.
- Presenter rule from design gap 8: use only Step during the walkthrough; a manual `POST /runs` between steps can overwrite `degraded_revision_id`.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1", "1.2"] },
    { "id": 1, "tasks": ["1.3"] },
    { "id": 2, "tasks": ["2.1"] },
    { "id": 3, "tasks": ["2.2", "2.3"] },
    { "id": 4, "tasks": ["2.4"] },
    { "id": 5, "tasks": ["2.5", "3.1", "3.2"] },
    { "id": 6, "tasks": ["3.3", "3.4", "3.5"] },
    { "id": 7, "tasks": ["3.6"] },
    { "id": 8, "tasks": ["4"] },
    { "id": 9, "tasks": ["5.1", "5.2", "5.3", "5.4", "5.5"] },
    { "id": 10, "tasks": ["6.1", "6.2", "6.4", "6.5"] },
    { "id": 11, "tasks": ["6.3", "6.6", "6.7", "6.8"] },
    { "id": 12, "tasks": ["6.9", "6.10"] },
    { "id": 13, "tasks": ["6.11"] },
    { "id": 14, "tasks": ["7"] },
    { "id": 15, "tasks": ["8.1"] },
    { "id": 16, "tasks": ["8.2"] },
    { "id": 17, "tasks": ["8.3"] },
    { "id": 18, "tasks": ["8.4", "8.5"] },
    { "id": 19, "tasks": ["9"] }
  ]
}
```
