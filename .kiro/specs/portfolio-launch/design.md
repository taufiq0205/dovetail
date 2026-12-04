# Design Document

## Overview

Portfolio-launch adds a reproducible benchmark harness and portfolio documentation around the existing Dovetail app, changing no product behaviour. The work has two code deliverables and three documentation deliverables:

1. **Benchmark_CLI** (`backend/src/dovetail/benchmark/`): a new outer layer that runs the existing `DemoRunner` over four datasets and ten seeds against throwaway data directories, then writes JSON and Markdown results.
2. **Screenshot_Script** (`frontend/e2e/screenshots.ts`): a Playwright script, run by its own config so it stays out of `pnpm e2e`, that captures four PNGs of the running app.
3. **Committed_Results** under `docs/`, the **README** rewrite with an embedded **Architecture_Diagram**, and archiving of `HACKATHON_HANDOFF.md`.

The central design finding, confirmed by reading the code, is that **no backend API or service change is needed**. `AppState.create(data_dir)` already defaults `scenario_root` to `data_dir`, and `DemoRunner` reads its scenario from `<data_dir>/scenario/scenario_config.json` through `ensure_scenario()`. That config's `random_seed` is the single value that drives both the split (`partition_rows`) and every model fit (`fit_family(..., cfg.random_seed)`). So one Run is: write a scratch `scenario/` whose config carries the chosen seed, build an `AppState` on it, and call `DemoRunner(state).run()`.

## Architecture

```
backend/src/dovetail/
  benchmark/              # NEW outer layer (CLI). Depends inward on services + domain only.
    __init__.py
    cli.py                # argparse, orchestration, results writing
    datasets.py           # Benchmark_Dataset -> scratch scenario/ materialisation
  services/demo.py        # DemoRunner  (unchanged)
  services/scenario_swap.py   # build_config  (reused, unchanged)
  domain/dataset_check.py     # check_dataset (reused, unchanged)
  api/state.py            # AppState.create (reused, unchanged)
```

The CLI is strictly an outer layer: it imports `AppState`, `DemoRunner`, `build_config`, `check_dataset`, and the scenario loader, and calls them. Nothing in `services/`, `domain/`, `api/` or `infra/` imports from `benchmark/`, preserving the inward dependency rule in `AGENTS.md`.

Registration in `backend/pyproject.toml`:

```toml
[project.scripts]
dovetail-api = "dovetail.api.main:run"
dovetail-bench = "dovetail.benchmark.cli:main"
```

### How a Run reuses the demo unchanged

```python
# benchmark/cli.py  (run_one, simplified)
def run_one(dataset: BenchmarkDataset, seed: int, scenario_source: Path) -> RunRecord:
    scratch = Path(tempfile.mkdtemp(prefix="dovetail-bench-"))
    try:
        reason = materialise(dataset, seed, scratch / "scenario", scenario_source)
        if reason is not None:               # failed the reused dataset check
            return RunRecord(dataset.name, seed, status="stopped", reason=reason)
        state = AppState.create(scratch)      # scenario_root defaults to scratch
        steps = DemoRunner(state).run()       # baseline..reconstruction, thresholds unchanged
        state.history.close()                 # release the sqlite handle before cleanup
        return RunRecord(dataset.name, seed, status="completed",
                         scores=stage_scores(steps, state.scenario.config.primary_metric))
    except DemoCheckFailure as exc:
        return RunRecord(dataset.name, seed, status="stopped",
                         reason=str(exc))  # "<step>: measured <m> vs threshold <t>"
    except Exception as exc:                  # noqa: BLE001 - record and keep going
        return RunRecord(dataset.name, seed, status="errored", reason=f"{type(exc).__name__}: {exc}")
    finally:
        shutil.rmtree(scratch, ignore_errors=True)
```

`scenario_source` is the repository `data/scenario/` directory, read-only. The scratch directory holds every write of the Run (models, revisions, `history.sqlite`), and is removed in `finally` whether the Run completes, stops or errors.

### Turning sklearn datasets into a scenario the demo accepts

`materialise` reuses the existing building blocks rather than adding new config or validation logic:

```python
# benchmark/datasets.py
def materialise(dataset, seed, scenario_dir, scenario_source) -> str | None:
    """Write scenario/dataset.csv + scenario/scenario_config.json. Return a stop reason or None."""
    scenario_dir.mkdir(parents=True)
    if dataset.name == "dry_bean":
        # Copy the bundled files, then rewrite only random_seed in the copied config.
        shutil.copytree(scenario_source, scenario_dir, dirs_exist_ok=True)
        cfg = json.loads((scenario_dir / "scenario_config.json").read_text())
        cfg["random_seed"] = seed
    else:
        frame = dataset.load()                         # sklearn load_*(as_frame=True), offline
        report = check_dataset(frame, label_column=LABEL)   # reused domain check
        if not report.ok:
            return report.errors[0].message            # honest stop reason (see digits below)
        frame.to_csv(scenario_dir / "dataset.csv", index=False)
        cfg = build_config(dataset.name, LABEL, report.feature_columns, report.rows)  # reused
        cfg["random_seed"] = seed
    (scenario_dir / "scenario_config.json").write_text(json.dumps(cfg, indent=2))
    return None
```

- Dry Bean reuses the bundled, already-valid config and only overrides `random_seed`.
- Each sklearn dataset becomes a DataFrame (`load_wine/load_breast_cancer/load_digits(as_frame=True)`), is validated by the unchanged `check_dataset`, written as `dataset.csv`, and gets a config from the unchanged `build_config`. `build_config` sets `random_seed = DEFAULT_SEED`, so the CLI overrides that one field with the Run's seed. Nothing else in the config is produced by new code.

**digits edge case (resolved):** `load_digits` has 64 feature columns, and the unchanged `check_dataset` caps features at `MAX_FEATURES = 60`. Because the Demo_Check thresholds and dataset caps must not change (R1.5, R11.1), digits fails `check_dataset` and every digits Run is recorded as `stopped` with reason `"64 features; the limit is 60. ..."`. Its dataset row in the results shows that reason in place of scores (R4.4), and the limitations section reports the stopped count (R10.2). This is the honest outcome the requirements ask for rather than loosening a cap. wine (178 rows, 13 features) and breast_cancer (569 rows, 30 features) pass `check_dataset`, but individual Runs can still be stopped by a Demo_Check. Those stops are recorded with their reason and thresholds stay unchanged. A scan of the default seeds found: wine 0/10 completed, breast_cancer 2/10 completed (seeds 3 and 8; the other 8 stopped), dry_bean 1/10 completed (seed 9; the other 9 stopped), digits 0/10 completed (all 10 stopped by the feature cap). All other stops are Demo_Check ties or near-misses. Tests that need a real completed run use breast_cancer seed 3.

## Components and Interfaces

### `benchmark/datasets.py`

```python
LABEL = "label"  # sklearn frames rename the target column to this before the check

@dataclass(frozen=True)
class BenchmarkDataset:
    name: str                        # "dry_bean" | "wine" | "breast_cancer" | "digits"
    load: Callable[[], pd.DataFrame] | None   # None for dry_bean (copied from disk)

DATASETS: dict[str, BenchmarkDataset]        # the four datasets, keyed by name
DEFAULT_SEEDS: tuple[int, ...] = tuple(range(10))
```

`load` for the sklearn entries returns `load_*(as_frame=True).frame` with the target column renamed to `LABEL`. Loading uses only the installed scikit-learn package, so no network access (R1.6).

### `benchmark/cli.py`

```python
@dataclass
class RunRecord:
    dataset: str
    seed: int
    status: Literal["completed", "stopped", "errored"]
    metric: str | None = None                 # primary_metric name for completed runs
    scores: StageScores | None = None
    reason: str | None = None

@dataclass
class StageScores:
    baseline: float
    degraded: float          # fallback stage primary_metric
    transplant: float
    reconstruction: float
    gap_recovery: float

def stage_scores(steps: list[StepResult], metric: str) -> StageScores: ...
def main(argv: list[str] | None = None) -> int: ...
```

CLI options (argparse):

| Option | Default | Effect |
| --- | --- | --- |
| `--dataset` (repeatable) | all four | restrict the Benchmark_Datasets (R1.3) |
| `--seed` (repeatable) | `0 through 9` | restrict the Seeds (R1.3, R5.2) |
| `--out` | required | output directory for the Results_Files (R4.5); the committed run uses `--out ../docs` from `backend/` |

`main` builds the run plan as the ordered cartesian product `datasets × seeds`, calls `run_one` for each, collects `RunRecord`s, prints a per-dataset completed/stopped/errored summary plus every stopped/errored Run with its reason (R3.4, R3.5), writes the two Results_Files, and returns a non-zero exit code only on an internal CLI error (a stopped or errored Run is a normal, recorded outcome, so it does not fail the process).

`stage_scores` maps the `StepResult` list from `DemoRunner.run()`:

- `baseline` = `steps[0].primary_metric`
- `degraded` = `steps[2].primary_metric` (fallback)
- `transplant` = `steps[3].primary_metric`
- `reconstruction` = `steps[4].primary_metric`
- `gap_recovery` = `steps[4].detail["gap_recovery"]` (already computed by `domain.reconstruction.gap_recovery`)

### Results files

`docs/benchmark_results.json`:

```json
{
  "command": "dovetail-bench --out ../docs",
  "seeds": [0, 1, 2, 3, 4, 5, 6, 7, 8, 9],
  "versions": {"python": "3.13.14", "scikit_learn": "1.9.1"},
  "runs": [
    {"dataset": "breast_cancer", "seed": 3, "status": "completed", "metric": "macro_f1",
     "scores": {"baseline": 0.97, "degraded": 0.94, "transplant": 0.96,
                "reconstruction": 0.95, "gap_recovery": 0.41}},
    {"dataset": "digits", "seed": 0, "status": "stopped",
     "reason": "64 features; the limit is 60. This is a CPU-friendly limit for the demo."}
  ]
}
```

Versions come from `platform.python_version()` and `sklearn.__version__` (R4.6). `command` is reconstructed from the parsed options so the committed file names the exact invocation.

`docs/benchmark_results.md`: one table row per Benchmark_Dataset with mean ± standard deviation over **completed** Runs only, and the completed-Run count (R4.2, R4.3). A dataset with zero completed Runs shows its stop reason in place of scores (R4.4).

| Dataset | Runs | Baseline | Degraded | Transplant | Reconstruction | Gap recovery |
| --- | --- | --- | --- | --- | --- | --- |
| Dry Bean | 1/10 | ... | ... | ... | ... | ... |
| Wine | 0/10 | stopped: see the per-seed reasons | | | | |
| Breast cancer | 2/10 | ... | ... | ... | ... | ... |
| Digits | 0/10 | stopped: 64 features; the limit is 60. | | | | |

Mean and standard deviation use Python's `statistics.mean` / `statistics.pstdev` (population standard deviation) over the completed Runs; a single completed Run shows `± 0.00`.

### Screenshot_Script

`frontend/e2e/screenshots.ts` is a Playwright test file that reuses `Backend` and `seed` from `frontend/e2e/backend.ts` (same temp-data-dir pattern the existing e2e suite uses). It drives the UI through the demo stages and saves four PNGs to `docs/images/`:

1. `canvas.png` — the assembled graph after seeding.
2. `failure.png` — after the Failure stage.
3. `transplant.png` — after the Transplant stage.
4. `recovery.png` — the Recovery card after Reconstruction.

It is kept out of `pnpm e2e` by **testMatch**: the default config collects `*.spec.ts` / `*.test.ts`, so `screenshots.ts` is never picked up by `pnpm e2e` (R7.5). A dedicated config runs only it:

```ts
// frontend/playwright.screenshots.config.ts
import base from "./playwright.config";
export default { ...base, testMatch: /e2e\/screenshots\.ts$/ };
```

```json
// frontend/package.json scripts (add one line)
"screenshots": "playwright test --config playwright.screenshots.config.ts"
```

The README documents `pnpm screenshots` (with the backend and frontend running) as the regeneration command (R7.4).

### Documentation deliverables

- **README rewrite**: sections for overview, screenshots, architecture, quick start, reproducing experiments, results, limitations, future research directions, tests, and data attribution (R8.2). Removes the hackathon line and all hackathon references (R8.1), keeps the Dry Bean CC BY 4.0 attribution and the link to `data/scenario/README.md` (R8.3), lists one deduplicated command set (R8.4), and links `DEMO_GUIDE.md`, `BRING_YOUR_OWN_DATASET.md`, `DOVETAIL.md` (R8.5). It links the Markdown results and states the exact regenerate command (R6.3, R6.4), and takes every limitation/future number from the Committed_Results (R10).
- **Architecture_Diagram**: a Mermaid `flowchart` in the README (R9) showing the frontend (canvas, panels, Zustand store, API client), the `api/` layer and event stream, `services/`, `domain/`, `infra/` (SQLite + file stores), the data directory, with dependency arrows from `api/` and `infra/` inward to `services/` and `domain/`, and the Benchmark_CLI calling the Demo_Pipeline.
- **Archive**: `HACKATHON_HANDOFF.md` moves to `docs/archive/HACKATHON_HANDOFF.md` (git `mv`), so it exists only under an archive directory (R8.6).
- **.gitignore**: already excludes `data/artifacts/`, `data/revisions/`, `data/*.sqlite`, `data/custom/`. The scratch dirs live under the OS temp dir, so they are never in the repo; no `.gitignore` change is required for them (R6.5). The Committed_Results are small text files committed under `docs/` (R6.1, R6.2 — well under 200 KB).

## Data Models

The scratch scenario config is the existing `ScenarioConfig` shape (see `domain/scenario.py`); the CLI only ever sets `random_seed` to the Run's seed and otherwise reuses `build_config` output or the bundled config. `RunRecord`, `StageScores`, and `BenchmarkDataset` above are plain dataclasses internal to `benchmark/`; the JSON Results_File is their serialised form.

## Error Handling

- **Demo_Check failure** (`DemoCheckFailure`): caught in `run_one`, recorded as `stopped` with step, measured value and threshold; the loop continues (R3.1, R3.2).
- **Dataset check failure** (`check_dataset` returns `ok=False`, e.g. digits): recorded as `stopped` with the first error message before any `AppState` is built; the loop continues (R3.2, R3.6, R4.4).
- **Any other exception**: caught as `errored` with `type: message`; the loop continues (R3.3).
- **Cleanup**: the scratch directory is removed in `finally`; `history.close()` runs before cleanup so the sqlite handle is released. Cleanup failures are swallowed (`ignore_errors=True`) because the directory is disposable temp state.
- **Isolation**: the CLI only reads `data/scenario/` and only writes under the scratch dir and `--out`. It never reads or writes the directory named by `DOVETAIL_DATA_DIR` (R2.4).

## Correctness Properties

*A property is a characteristic or behavior that should hold true across all valid executions of a system — a formal statement about what the system should do. Properties bridge human-readable specifications and machine-verifiable correctness guarantees.*

Prework classified the acceptance criteria. Many are configuration or documentation checks (R1.1, R1.5, R1.6, R6.*, R7.*, R8.*, R9.*, R10.*, R11.1) verified by SMOKE or review, not property tests. R1.4 and R11.3 are verified by a single small end-to-end EXAMPLE test. The criteria whose behaviour varies with input, and are cheap to exercise with `run_one` stubbed, become the properties below. Reproducibility (R5.1) is genuinely input-varying but expensive, so it is validated as an INTEGRATION test (two runs of one small dataset), stated here as Property 5 for traceability.

### Property 1: Run plan is the dataset × seed product, seed-faithful

For any non-empty selection of Benchmark_Datasets and Seeds, the Runs the Benchmark_CLI executes equal the ordered cartesian product of the selected datasets and seeds (one Run per pair), and each Run's scenario config `random_seed` equals that Run's Seed.

**Validates: Requirements 1.2, 1.3, 5.2**

### Property 2: Source data is untouched and writes stay in the scratch dir

For any Run over any Benchmark_Dataset and Seed, the bytes of `data/scenario/` and of the directory named by `DOVETAIL_DATA_DIR` are identical before and after the Run, and every file the Run creates lies inside that Run's Scratch_Data_Dir.

**Validates: Requirements 2.1, 2.2, 2.4**

### Property 3: Every Run deletes its scratch directory

For any Run, whether it completes, is stopped by a check, or errors, the Scratch_Data_Dir created for that Run does not exist after the Run returns.

**Validates: Requirements 2.3**

### Property 4: Every Run outcome is recorded and the session continues

For any sequence of Runs where each Run completes, raises `DemoCheckFailure`, or raises another error, the Benchmark_CLI produces exactly one RunRecord per Run with the matching status (`completed` / `stopped` / `errored`) and a reason for the non-completed ones, and the number of RunRecords equals the number of planned Runs.

**Validates: Requirements 3.1, 3.2, 3.3, 3.4**

### Property 5: Identical inputs give identical stage scores

For any Benchmark_Dataset and Seed, two Runs with the same Seed and the same installed package versions produce identical Stage_Scores.

**Validates: Requirements 5.1**

### Property 6: Summary statistics use only completed Runs

For any set of RunRecords for a Benchmark_Dataset, each reported mean and standard deviation is computed only from the completed Runs, the reported count equals the number of completed Runs, and when there are zero completed Runs the row shows a stop reason in place of scores.

**Validates: Requirements 4.2, 4.3, 4.4**

## Testing Strategy

**Unit / property tests** (fast, in `backend/tests/`):

- Property 1, 4, 6 run against `run_one` replaced by a stub returning canned `RunRecord`s, so they test the orchestration and aggregation logic without training. Property tests use at least 100 generated selections / outcome sequences and are tagged `Feature: portfolio-launch, Property N: ...`.
- Property 2 and 3 run a real single small Run (breast_cancer, seed 3) and assert, via a recursive hash of `data/scenario/` and a check that the scratch path is gone, that isolation and cleanup hold. These are closer to integration cost, so they use a handful of examples, not 100 iterations.

**Integration / example tests**:

- R1.4 and R11.3: one end-to-end test runs `run_one` (or `main --dataset breast_cancer --seed 3 --out tmp`) and asserts the JSON Results_File has the documented structure with one `completed` run whose steps came from `DemoRunner` (the three base organs trained). This is the required single-small-dataset automated test.
- Property 5 (reproducibility): run breast_cancer seed 3 twice and assert equal Stage_Scores.

**Unchanged-behaviour checks** (R11.2): the existing `uv run pytest`, `pnpm test`, `pnpm lint`, `pnpm typecheck` must still pass; the benchmark adds only the new `benchmark/` module and its tests and touches no product code.

Property test configuration: minimum 100 iterations for the stub-backed properties (1, 4, 6); example-backed properties (2, 3, 5) use representative cases because each executes a real training Run.
