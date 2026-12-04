# Requirements Document

## Introduction

Dovetail started as a hackathon submission. This feature turns the repository into a portfolio project by delivering five items: a professional GitHub README with screenshots, a system architecture diagram, reproducible experiments across multiple datasets, quantitative model recovery results, and documented limitations with future research directions.

The experiments reuse the existing demo pipeline (`backend/src/dovetail/services/demo.py`), which trains `logreg`, `randforest` and `histgb` and runs the Baseline, Failure, Fallback, Transplant and Reconstruction stages. The datasets are the bundled Dry Bean scenario and three scikit-learn built-in datasets, so the benchmark needs no network access. The product UI, Presenter mode, `frontend/src/lib/guide.ts`, the UCI presets in `backend/src/dovetail/domain/dataset_presets.py`, and the demo check thresholds stay unchanged.

## Glossary

- **Benchmark_CLI**: The new command-line entry point (for example `uv run dovetail-bench`) that runs the Demo_Pipeline over every Benchmark_Dataset and Seed and writes the Results_Files.
- **Demo_Pipeline**: The existing `DemoRunner` sequence in `backend/src/dovetail/services/demo.py` that runs the Baseline, Failure, Fallback, Transplant and Reconstruction stages with the models `logreg`, `randforest` and `histgb`.
- **Demo_Check**: A pass condition inside the Demo_Pipeline (for example, baseline above the majority-class score) that raises `DemoCheckFailure`, which the API reports as HTTP 409.
- **Benchmark_Dataset**: One of Dry Bean (read from `data/scenario/`), scikit-learn `load_wine`, scikit-learn `load_breast_cancer`, or scikit-learn `load_digits`.
- **Seed**: The integer written to the scenario `random_seed` that controls the data split and seeded model training for one run.
- **Run**: One execution of the Demo_Pipeline for one Benchmark_Dataset and one Seed.
- **Scratch_Data_Dir**: A temporary data directory created by the Benchmark_CLI for one Run and removed after the Run.
- **Stage_Scores**: The primary metric values of one Run: baseline, degraded (Fallback stage), transplant, and reconstruction, plus the gap recovery value from `dovetail.domain.reconstruction.gap_recovery`.
- **Results_Files**: The JSON file with per-Run Stage_Scores and the Markdown file with per-dataset mean ± standard deviation tables, both written by the Benchmark_CLI.
- **Committed_Results**: The copy of the Results_Files stored in the repository under `docs/` and linked from the README.
- **Screenshot_Script**: A Playwright script under `frontend/e2e/` that drives the running app and saves PNG screenshots to `docs/images/`.
- **README**: The repository root `README.md`.
- **Architecture_Diagram**: A Mermaid diagram embedded in the README.

## Requirements

### Requirement 1: Benchmark CLI runs the demo per dataset and seed

**User Story:** As a reviewer of the portfolio, I want one command that reruns the recovery experiment on several datasets, so that I can reproduce the reported numbers on my own CPU.

#### Acceptance Criteria

1. THE Benchmark_CLI SHALL be registered as a `[project.scripts]` entry in `backend/pyproject.toml` and run with `uv run` from `backend/`.
2. WHEN the Benchmark_CLI is started without dataset or seed options, THE Benchmark_CLI SHALL execute one Run for each of the 4 Benchmark_Datasets and each of 10 Seeds (0 through 9).
3. WHERE the user passes dataset or seed options, THE Benchmark_CLI SHALL execute Runs only for the selected Benchmark_Datasets and Seeds.
4. THE Benchmark_CLI SHALL execute each Run through the Demo_Pipeline with the models `logreg`, `randforest` and `histgb`.
5. THE Benchmark_CLI SHALL use the Demo_Check thresholds defined in the Demo_Pipeline and the dataset limits in `backend/src/dovetail/domain/dataset_check.py` without modification.
6. THE Benchmark_CLI SHALL load the scikit-learn Benchmark_Datasets from the installed scikit-learn package without network access.

### Requirement 2: Benchmark isolation from repository data

**User Story:** As the project owner, I want the benchmark to leave my data directories untouched, so that running experiments never damages the bundled scenario or my local state.

#### Acceptance Criteria

1. WHEN a Run starts, THE Benchmark_CLI SHALL create a new Scratch_Data_Dir and point the Demo_Pipeline at that Scratch_Data_Dir.
2. THE Benchmark_CLI SHALL read the Dry Bean files from `data/scenario/` and write all Run state only inside the Scratch_Data_Dir.
3. WHEN a Run finishes or fails, THE Benchmark_CLI SHALL delete the Scratch_Data_Dir of that Run.
4. THE Benchmark_CLI SHALL leave the contents of `data/scenario/` and the directory named by `DOVETAIL_DATA_DIR` byte-identical before and after a benchmark session.

### Requirement 3: Recording stopped runs

**User Story:** As a reviewer, I want runs stopped by demo checks reported honestly, so that the results do not hide datasets where the method fails.

#### Acceptance Criteria

1. IF a Demo_Check fails during a Run, THEN THE Benchmark_CLI SHALL record the Run as stopped with the failing stage name, the measured value and the threshold.
2. IF a Demo_Check or the dataset check (`check_dataset`) fails during a Run, THEN THE Benchmark_CLI SHALL continue with the remaining Runs.
3. IF a Run raises an error other than a Demo_Check failure, THEN THE Benchmark_CLI SHALL record the Run as errored with the error message and continue with the remaining Runs.
4. THE Benchmark_CLI SHALL report, for each Benchmark_Dataset, the count of completed, stopped and errored Runs.
5. WHEN the benchmark session ends with one or more stopped or errored Runs, THE Benchmark_CLI SHALL print each stopped or errored Run with its Benchmark_Dataset, Seed and reason.
6. IF `check_dataset` rejects a Benchmark_Dataset during a Run, THEN THE Benchmark_CLI SHALL record the Run as stopped with the first error message from the dataset check, without changing any dataset limit.

### Requirement 4: Results files

**User Story:** As a reviewer, I want machine-readable and human-readable results, so that I can both inspect raw numbers and read a summary table.

#### Acceptance Criteria

1. WHEN the benchmark session ends, THE Benchmark_CLI SHALL write a JSON Results_File containing, for each Run, the Benchmark_Dataset, Seed, primary metric name, Run status and Stage_Scores.
2. WHEN the benchmark session ends, THE Benchmark_CLI SHALL write a Markdown Results_File with one table row per Benchmark_Dataset showing the mean ± standard deviation of baseline, degraded, transplant, reconstruction and gap recovery over the completed Runs.
3. THE Benchmark_CLI SHALL compute each mean and standard deviation only from completed Runs and show the completed and total Run counts next to each table row. A Benchmark_Dataset row with stopped Runs SHALL list the reason for each stop.
4. IF a Benchmark_Dataset has zero completed Runs, THEN THE Benchmark_CLI SHALL show that Benchmark_Dataset's table row with the stopped reason in place of scores.
5. THE Benchmark_CLI SHALL write the Results_Files to the output directory given by a required `--out` option.
6. THE JSON Results_File SHALL record the Benchmark_CLI command line, the Seeds used, and the installed versions of Python and scikit-learn.

### Requirement 5: Reproducibility

**User Story:** As a reviewer, I want identical inputs to give identical numbers, so that I can trust the committed results.

#### Acceptance Criteria

1. WHEN the Benchmark_CLI runs twice with the same Benchmark_Datasets, Seeds and installed package versions on the same machine, THE Benchmark_CLI SHALL produce identical Stage_Scores in both JSON Results_Files.
2. THE Benchmark_CLI SHALL pass each Seed to the scenario `random_seed` of the corresponding Run.

### Requirement 6: Committed quantitative recovery results

**User Story:** As a hiring manager reading the repository, I want the recovery numbers visible without running anything, so that I can judge the results in a minute.

#### Acceptance Criteria

1. THE repository SHALL contain Committed_Results produced by one Benchmark_CLI session with default datasets and seeds, run from `backend/` as `uv run dovetail-bench --out ../docs`.
2. THE Committed_Results SHALL total less than 200 KB.
3. THE README SHALL link to the Markdown Committed_Results file and show the per-dataset summary table or a link to the table.
4. THE README SHALL state the exact command that regenerates the Committed_Results.
5. THE repository SHALL exclude Scratch_Data_Dir contents, model artifacts and datasets from git.

### Requirement 7: Screenshots

**User Story:** As a visitor to the GitHub page, I want screenshots of the canvas and recovery stages, so that I understand the product before installing it.

#### Acceptance Criteria

1. THE Screenshot_Script SHALL use the Playwright installation already present in `frontend/`.
2. WHEN the Screenshot_Script runs against a running backend and frontend, THE Screenshot_Script SHALL save PNG screenshots of the assembled canvas, the Failure stage, the Transplant stage, and the Recovery card after Reconstruction to `docs/images/`.
3. THE README SHALL embed the screenshots from `docs/images/` with descriptive alt text.
4. THE README SHALL state the command that regenerates the screenshots.
5. THE Screenshot_Script SHALL run separately from the default `pnpm e2e` test suite.

### Requirement 8: README rewrite

**User Story:** As a visitor to the GitHub page, I want a README that explains what Dovetail is, why it matters and how to run it, so that the project reads as a finished portfolio piece.

#### Acceptance Criteria

1. THE README SHALL omit the line "Built for the Kiroween hackathon (Frankenstein category)." and all other hackathon references.
2. THE README SHALL contain sections for overview, screenshots, architecture, quick start, reproducing experiments, results, limitations, future research directions, tests, and data attribution.
3. THE README SHALL keep the Dry Bean CC BY 4.0 attribution and the link to `data/scenario/README.md`.
4. THE README SHALL list a single deduplicated set of setup and test commands.
5. THE README SHALL link to `DEMO_GUIDE.md`, `BRING_YOUR_OWN_DATASET.md` and `DOVETAIL.md`.
6. WHEN the README rewrite is complete, THE repository SHALL contain `HACKATHON_HANDOFF.md` only under an archive directory, or not at all.

### Requirement 9: Architecture diagram

**User Story:** As an engineer reviewing the code, I want a diagram of the system, so that I can find the parts I care about without reading every file.

#### Acceptance Criteria

1. THE README SHALL contain the Architecture_Diagram as a Mermaid code block that GitHub renders.
2. THE Architecture_Diagram SHALL show the frontend (canvas, panels, Zustand store, API client), the FastAPI `api/` layer and event stream, the `services/` layer, the `domain/` layer, the `infra/` SQLite and file stores, and the data directory.
3. THE Architecture_Diagram SHALL show dependency arrows from `api/` and `infra/` toward `services/` and `domain/`, matching the inward dependency rule in `AGENTS.md`.
4. THE Architecture_Diagram SHALL show the Benchmark_CLI calling the Demo_Pipeline.

### Requirement 10: Limitations and future research directions

**User Story:** As a researcher reading the project, I want the limits and open questions stated plainly, so that I can judge what the results do and do not show.

#### Acceptance Criteria

1. THE README SHALL contain a limitations section that names the fixed model set (`logreg`, `randforest`, `histgb`), the tabular-classification-only scope, the CPU-only small-dataset scale, the Benchmark_Datasets used, and the Demo_Check thresholds that can stop a valid dataset.
2. THE limitations section SHALL reference the stopped and errored Run counts from the Committed_Results.
3. THE README SHALL contain a future research directions section with at least 3 concrete directions, each stated in one or two sentences.
4. THE limitations and future research sections SHALL take every number from the Committed_Results.

### Requirement 11: Unchanged product behavior

**User Story:** As the project owner, I want the portfolio work to leave the app as it is, so that the demo and Presenter mode keep working.

#### Acceptance Criteria

1. THE feature SHALL leave Presenter mode, `frontend/src/lib/guide.ts`, `backend/src/dovetail/domain/dataset_presets.py`, the dataset limits in `backend/src/dovetail/domain/dataset_check.py` and the Demo_Check thresholds unchanged.
2. WHEN the feature is complete, THE backend test suite (`uv run pytest`) and the frontend checks (`pnpm test`, `pnpm lint`, `pnpm typecheck`) SHALL pass.
3. THE Benchmark_CLI SHALL have at least one automated test that runs a single small Benchmark_Dataset with one Seed and checks the Results_Files structure.
