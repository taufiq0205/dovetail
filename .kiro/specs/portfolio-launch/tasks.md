# Implementation Plan: portfolio-launch

## Overview

Each top-level task from 1 to 4 maps to one feature branch and one pull request, following `AGENTS.md`. Task 5 runs the final validation on `main` after the four PRs are merged. All code is Python (backend, `uv`, `pytest`, `hypothesis`) and TypeScript (frontend, Playwright). No product code, `guide.ts`, `dataset_presets.py`, Presenter mode, or Demo_Check threshold changes.

The user handles every push, PR creation, PR merge and branch deletion. Each task ends with a local commit on its branch, and the agent stops there.

The digits dataset is expected to be recorded as `stopped` in every Run: it has 64 features and the unchanged `check_dataset` caps features at `MAX_FEATURES = 60`. Do not change any threshold or cap to make it pass.

## Tasks

- [ ] 1. Benchmark CLI and its tests (branch `feat/benchmark-cli`)
  - [x] 1.1 Create `backend/src/dovetail/benchmark/__init__.py` and `benchmark/datasets.py`
    - Define `LABEL = "label"`, the frozen `BenchmarkDataset` dataclass, `DATASETS` (`dry_bean`, `wine`, `breast_cancer`, `digits`) and `DEFAULT_SEEDS = tuple(range(10))`
    - sklearn loaders call `load_*(as_frame=True).frame` and rename the target column to `LABEL`; no network access
    - Implement `materialise(dataset, seed, scenario_dir, scenario_source) -> str | None`: Dry Bean copies `data/scenario/` and overrides only `random_seed`; sklearn datasets go through the unchanged `check_dataset` and `build_config`, then override `random_seed`; return `report.errors[0].message` when the check fails
    - Never write to `scenario_source`
    - _Requirements: 1.5, 1.6, 2.2, 3.6, 5.2, 11.1_

  - [x] 1.2 Create `benchmark/cli.py` with `StageScores`, `RunRecord`, `stage_scores` and `run_one`
    - `stage_scores` maps `DemoRunner.run()` steps 0, 2, 3, 4 and `steps[4].detail["gap_recovery"]`
    - `run_one` creates a `tempfile.mkdtemp` scratch dir, calls `materialise`, builds `AppState.create(scratch)`, runs `DemoRunner(state).run()`, closes `state.history`, and removes the scratch dir in `finally`
    - Record a `materialise` stop reason as `stopped` before building `AppState`
    - Record `DemoCheckFailure` as `stopped` with `str(exc)` (step, measured value and threshold); record any other exception as `errored` with `type: message`
    - Import only from `services/`, `domain/`, `api/state.py` and the scenario loader; nothing outside `benchmark/` imports it
    - _Requirements: 1.4, 1.5, 2.1, 2.2, 2.3, 3.1, 3.3, 3.6_

  - [x] 1.3 Add `main`, results writing and the script entry
    - argparse options: repeatable `--dataset` (default all four), repeatable `--seed` (default `0 through 9`), required `--out`
    - Build the ordered `datasets × seeds` plan and call `run_one` for each pair; continue after stopped or errored Runs
    - Print per-dataset completed/stopped/errored counts and every stopped or errored Run with dataset, seed and reason
    - Write `benchmark_results.json` (command reconstructed from the parsed options, seeds, `platform.python_version()`, `sklearn.__version__`, runs) and `benchmark_results.md` (one row per dataset, `statistics.mean` ± `statistics.pstdev` over completed Runs only, `completed/total` count, stop reason in place of scores when zero Runs completed)
    - Return non-zero only on an internal CLI error
    - Add `dovetail-bench = "dovetail.benchmark.cli:main"` under `[project.scripts]` in `backend/pyproject.toml`, then run `uv sync`
    - _Requirements: 1.1, 1.2, 1.3, 3.2, 3.4, 3.5, 4.1, 4.2, 4.3, 4.4, 4.5, 4.6_

  - [ ]* 1.4 Write property test for the run plan in `backend/tests/test_benchmark_plan.py`
    - **Property 1: Run plan is the dataset × seed product, seed-faithful**
    - Stub `run_one`; generate non-empty dataset and seed selections with hypothesis (at least 100 examples); assert the call order equals the cartesian product and each call receives its Seed
    - Tag: `Feature: portfolio-launch, Property 1`
    - **Validates: Requirements 1.2, 1.3, 5.2**

  - [ ]* 1.5 Write property test for outcome recording in `backend/tests/test_benchmark_outcomes.py`
    - **Property 4: Every Run outcome is recorded and the session continues**
    - Stub the training call to complete, raise `DemoCheckFailure`, or raise another error per generated sequence (at least 100 examples); assert one RunRecord per planned Run with matching status and a reason for non-completed Runs
    - Tag: `Feature: portfolio-launch, Property 4`
    - **Validates: Requirements 3.1, 3.2, 3.3, 3.4**

  - [ ]* 1.6 Write property test for summary statistics in `backend/tests/test_benchmark_summary.py`
    - **Property 6: Summary statistics use only completed Runs**
    - Generate mixed RunRecord lists (at least 100 examples); assert means and pstdevs come only from completed Runs, the count equals the completed Runs, and a zero-completed dataset shows its stop reason
    - Tag: `Feature: portfolio-launch, Property 6`
    - **Validates: Requirements 4.2, 4.3, 4.4**

  - [ ]* 1.7 Write property test for source isolation in `backend/tests/test_benchmark_isolation.py`
    - **Property 2: Source data is untouched and writes stay in the scratch dir**
    - Run one real breast_cancer Run (seed 3) and one Dry Bean `materialise` call; compare a recursive hash of `data/scenario/` and of a `DOVETAIL_DATA_DIR` temp dir before and after
    - Tag: `Feature: portfolio-launch, Property 2`
    - **Validates: Requirements 2.1, 2.2, 2.4**

  - [x] 1.8 Write the end-to-end benchmark test in `backend/tests/test_benchmark_run.py`
    - Call `main(["--dataset", "breast_cancer", "--seed", "3", "--out", tmp_path])`; assert both Results_Files exist, the JSON has `command`, `seeds`, `versions` and one `completed` run with all five Stage_Scores, and the Markdown has a Breast Cancer row with `1/1`
    - Required by R11.3, so it is not optional
    - _Requirements: 1.4, 4.1, 4.2, 4.6, 11.3_

  - [ ]* 1.9 Write property test for scratch cleanup in `backend/tests/test_benchmark_isolation.py`
    - **Property 3: Every Run deletes its scratch directory**
    - Capture the scratch path (patch `tempfile.mkdtemp`) for a completed breast_cancer Run (seed 3), a digits Run (stopped by `check_dataset`), and a Run forced to raise; assert the path is gone after each
    - Tag: `Feature: portfolio-launch, Property 3`
    - **Validates: Requirements 2.3**

  - [ ]* 1.10 Write reproducibility test in `backend/tests/test_benchmark_run.py`
    - **Property 5: Identical inputs give identical stage scores**
    - Run breast_cancer with seed 3 twice through `run_one`; assert equal Stage_Scores
    - Tag: `Feature: portfolio-launch, Property 5`
    - **Validates: Requirements 5.1**

  - [-] 1.11 Checkpoint: benchmark branch ready
    - Run `cd backend && uv run pytest tests/test_benchmark_*.py`, then the full `uv run pytest`
    - Confirm `git status` shows only `benchmark/`, the new tests, `pyproject.toml` and `uv.lock`; commit on `feat/benchmark-cli`
    - Ensure all tests pass, ask the user if questions arise. The user pushes and opens the PR.

- [ ] 2. Run the default benchmark and commit results (branch `docs/benchmark-results`)
  - [~] 2.1 Generate the Committed_Results
    - From `backend/`, run `uv run dovetail-bench --out ../docs` (all 4 datasets × 10 seeds, CPU only)
    - Writes `docs/benchmark_results.json` and `docs/benchmark_results.md`
    - _Requirements: 6.1, 4.5_

  - [~] 2.2 Verify the Committed_Results before committing
    - Every row shows completed/total counts, and stopped Runs list their reason. Expected from the earlier scan: digits `0/10` with the "64 features; the limit is 60." reason, wine `0/10`, breast_cancer `2/10` completed (seeds 3 and 8; 8 stopped), dry_bean `1/10` completed (seed 9; 9 stopped). All other stops are Demo_Check ties or near-misses
    - Report these outcomes to the user; they are not failures of this task
    - Combined size of the two files is under 200 KB
    - `git status` shows no changes under `data/` and no model artifacts, sqlite files or scratch dirs
    - If a non-digits dataset is stopped by a Demo_Check, keep the recorded outcome and report it to the user; do not change thresholds
    - Commit the two files on `docs/benchmark-results`
    - Ensure all tests pass, ask the user if questions arise. The user pushes and opens the PR.
    - _Requirements: 3.1, 3.6, 6.2, 6.5, 11.1_

- [ ] 3. Playwright screenshot script and images (branch `docs/screenshots`)
  - [~] 3.1 Add the screenshot config and script entry
    - Create `frontend/playwright.screenshots.config.ts` that spreads `playwright.config.ts` and sets `testMatch: /e2e\/screenshots\.ts$/`
    - Add `"screenshots": "playwright test --config playwright.screenshots.config.ts"` to `frontend/package.json` scripts
    - Revert any `packageManager` or `pnpm-lock.yaml` rewrite that `pnpm` makes
    - _Requirements: 7.1, 7.5_

  - [~] 3.2 Write `frontend/e2e/screenshots.ts`
    - Reuse `Backend` and `seed` from `frontend/e2e/backend.ts` (its own temp data dir and port 8765; the config's `webServer` starts the frontend on 3100)
    - Drive the demo stages and save `canvas.png`, `failure.png`, `transplant.png` and `recovery.png` to `docs/images/` (resolve the path from the repo root)
    - _Requirements: 7.1, 7.2_

  - [~] 3.3 Generate the images and confirm separation from `pnpm e2e`
    - Run `cd frontend && pnpm screenshots`; check the four PNGs exist and are readable
    - Run `pnpm exec playwright test --list` and confirm `screenshots.ts` is not listed
    - _Requirements: 7.2, 7.5_

  - [~] 3.4 Checkpoint: screenshots branch ready
    - Run `pnpm test`, `pnpm lint` and `pnpm typecheck` in `frontend/`
    - Commit the config, script, `package.json` change and the four PNGs on `docs/screenshots`
    - Ensure all tests pass, ask the user if questions arise. The user pushes and opens the PR.

- [ ] 4. README rewrite and handoff archive (branch `docs/portfolio-readme`, after PRs 2 and 3 are merged)
  - [~] 4.1 Archive `HACKATHON_HANDOFF.md`
    - `git mv HACKATHON_HANDOFF.md docs/archive/HACKATHON_HANDOFF.md`
    - Grep for links to `HACKATHON_HANDOFF.md` and update or remove them
    - _Requirements: 8.6_

  - [~] 4.2 Rewrite `README.md` structure and commands
    - Sections: overview, screenshots, architecture, quick start, reproducing experiments, results, limitations, future research directions, tests, data attribution
    - Remove the Kiroween line and every other hackathon reference
    - One deduplicated command set taken from `AGENTS.md` (setup, run, tests)
    - Embed the four `docs/images/*.png` with descriptive alt text and state `cd frontend && pnpm screenshots`
    - Link `docs/benchmark_results.md`, include its summary table, and state `cd backend && uv run dovetail-bench --out ../docs`
    - Keep the Dry Bean CC BY 4.0 attribution and the `data/scenario/README.md` link; link `DEMO_GUIDE.md`, `BRING_YOUR_OWN_DATASET.md`, `DOVETAIL.md`
    - _Requirements: 6.3, 6.4, 7.3, 7.4, 8.1, 8.2, 8.3, 8.4, 8.5_

  - [~] 4.3 Add the Mermaid Architecture_Diagram to the architecture section
    - `flowchart` with frontend (canvas, panels, Zustand store, API client), `api/` and event stream, `services/`, `domain/`, `infra/` (SQLite and file stores), data directory, and `dovetail-bench` calling `DemoRunner`
    - Arrows from `api/` and `infra/` point toward `services/` and `domain/`
    - _Requirements: 9.1, 9.2, 9.3, 9.4_

  - [~] 4.4 Write the limitations and future research sections
    - Limitations name the fixed model set (`logreg`, `randforest`, `histgb`), tabular-classification-only scope, CPU-only small-dataset scale, the four Benchmark_Datasets, and the Demo_Check thresholds and dataset caps that can stop a valid dataset (digits, 64 > 60 features), and note that wine completed 0/10 Runs because of Demo_Check stops
    - Quote stopped and errored Run counts and every other number from `docs/benchmark_results.json`
    - At least 3 future research directions, one or two sentences each; include one on tie-handling in the fallback and transplant Demo_Checks (ties and near-misses stop otherwise valid Runs)
    - _Requirements: 10.1, 10.2, 10.3, 10.4_

  - [~] 4.5 Checkpoint: README branch ready
    - Grep `README.md` for "hackathon" and "Kiroween" (expect none); check every relative link resolves to an existing file
    - Commit on `docs/portfolio-readme`
    - Ensure all tests pass, ask the user if questions arise. The user pushes and opens the PR.

- [~] 5. Final validation on `main` (after all four PRs are merged)
  - Run `cd backend && uv run pytest`
  - Run `cd frontend && pnpm test && pnpm lint && pnpm typecheck`
  - Confirm `git diff` against the pre-feature commit shows no change to `frontend/src/lib/guide.ts`, `backend/src/dovetail/domain/dataset_presets.py`, `backend/src/dovetail/domain/dataset_check.py`, `backend/src/dovetail/services/demo.py`, or Presenter mode files
  - Ensure all tests pass, ask the user if questions arise.
  - _Requirements: 11.1, 11.2_

## Notes

- Tasks marked with `*` are optional test sub-tasks. Task 1.8 is required because R11.3 asks for at least one automated benchmark test.
- Properties 1, 4 and 6 stub training and run at least 100 hypothesis examples. Properties 2, 3 and 5 run real breast_cancer seed 3 Runs, so they use a few examples.
- Push, PR creation, merge and branch deletion are the user's steps and are not tasks.
- Task 4 depends on PRs 2 and 3 being merged, because the README quotes the committed results and embeds the images.

## Task Dependency Graph

```json
{
  "waves": [
    { "id": 0, "tasks": ["1.1"] },
    { "id": 1, "tasks": ["1.2"] },
    { "id": 2, "tasks": ["1.3"] },
    { "id": 3, "tasks": ["1.4", "1.5", "1.6", "1.7", "1.8"] },
    { "id": 4, "tasks": ["1.9", "1.10"] },
    { "id": 5, "tasks": ["1.11"] },
    { "id": 6, "tasks": ["2.1"] },
    { "id": 7, "tasks": ["2.2"] },
    { "id": 8, "tasks": ["3.1"] },
    { "id": 9, "tasks": ["3.2"] },
    { "id": 10, "tasks": ["3.3"] },
    { "id": 11, "tasks": ["3.4"] },
    { "id": 12, "tasks": ["4.1"] },
    { "id": 13, "tasks": ["4.2"] },
    { "id": 14, "tasks": ["4.3"] },
    { "id": 15, "tasks": ["4.4"] },
    { "id": 16, "tasks": ["4.5"] },
    { "id": 17, "tasks": ["5"] }
  ]
}
```
