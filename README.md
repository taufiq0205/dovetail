# Dovetail

## Overview

Dovetail is a local machine learning workbench where independently trained models act as interchangeable organs. You assemble a classifier on a React Flow canvas, damage one component, watch the system adapt, transplant a substitute, and reconstruct lost behavior from recorded experience. Training, inference, failures and recovery run in a FastAPI backend, and everything runs on CPU. The full specification is in [DOVETAIL.md](DOVETAIL.md).

- **Assemble and run:** build a classifier graph on the canvas and run real predictions on the Dry Bean data.
- **Injure and adapt:** disable an organ and the controller routes through the surviving ones.
- **Transplant:** swap in a separately trained classifier after a compatibility check and evaluation.
- **Reconstruct:** train a student from recorded history and measure agreement and gap recovery. Set `DOVETAIL_DISTILLATION_COMPARE=1` to also compare a soft-label and a hard-label student.
- **Step-through demo:** **Step demo** walks Baseline, Failure, Fallback, Transplant and Reconstruction one at a time with a plain-language caption. **Run demo** plays all five stages in a few seconds. Presenter mode (**Actions → Presenter mode**) adds a notes strip and keyboard control.
- **Your own data:** **Actions → Use different dataset** offers four tested public datasets and a CSV upload with plain-language checks. See [BRING_YOUR_OWN_DATASET.md](BRING_YOUR_OWN_DATASET.md).

Follow [DEMO_GUIDE.md](DEMO_GUIDE.md) for the stage-by-stage walkthrough and replay.

Stack: Python 3.12+, FastAPI, NetworkX, scikit-learn and SQLite on the backend (managed with [uv](https://docs.astral.sh/uv/)); Next.js, TypeScript, React Flow, Tailwind CSS, shadcn/ui and Recharts on the frontend (managed with [pnpm](https://pnpm.io/)).

## Screenshots

![The Dovetail canvas with the classifier graph assembled from three models, a controller and a combiner](docs/images/canvas.png)

![The canvas after one organ is disabled, showing the failed component and the degraded score](docs/images/failure.png)

![The canvas after a separately trained classifier is transplanted in place of the failed organ](docs/images/transplant.png)

![The Recovery card comparing baseline, degraded, transplanted and reconstructed scores](docs/images/recovery.png)

Regenerate the images with `cd frontend && pnpm screenshots`.

## Architecture

Dependencies point inward: `api/` and `infra/` depend on `services/` and `domain/`, never the reverse.

```mermaid
flowchart LR
    subgraph FE["frontend/src (Next.js)"]
        canvas["React Flow canvas"]
        panels["Panels"]
        store["Zustand store"]
        client["API client (lib/api.ts)"]
        canvas --> store
        panels --> store
        store --> client
    end

    subgraph BE["backend/src/dovetail"]
        api["api/ routers"]
        events["api/events.py WebSocket stream"]
        services["services/ use cases"]
        domain["domain/ pure logic"]
        infra["infra/ stores"]
        api --> services
        api --> domain
        events --> domain
        infra --> services
        infra --> domain
        services --> domain
        api --> events
    end

    sqlite[("SQLite")]
    files[("File stores")]
    data[["Data directory (DOVETAIL_DATA_DIR)"]]
    bench["dovetail-bench CLI"]
    demo["DemoRunner (services/demo.py)"]

    client -->|HTTP| api
    events -->|/events| client
    infra --> sqlite
    infra --> files
    sqlite --> data
    files --> data
    bench --> demo
    demo -.- services
```

## Quick start

Run the API (http://127.0.0.1:8000) and the UI (http://localhost:3000) in two terminals:

```sh
cd backend && uv sync && uv run dovetail-api   # API
cd frontend && pnpm install && pnpm dev        # UI
```

- `DOVETAIL_DATA_DIR` changes the backend data directory. Use a throwaway one for demos, because switching datasets resets its state.
- `NEXT_PUBLIC_API_URL` points the frontend at a different API URL.
- The commands are the same on macOS, Linux and Windows.

## Reproducing experiments

The benchmark runs the full demo for each dataset and seed in a scratch directory and writes the results files:

```sh
cd backend && uv run dovetail-bench --out ../docs
```

It writes `benchmark_results.json` and `benchmark_results.md` to `docs/`. Repeat `--dataset` and `--seed` to narrow the run. The bundled data in `data/scenario/` is never modified.

## Results

Full results: [docs/benchmark_results.md](docs/benchmark_results.md), with the raw runs in [docs/benchmark_results.json](docs/benchmark_results.json). Mean ± population standard deviation over completed Runs only. The Runs column is completed/total.

| Dataset | Runs | Baseline | Degraded | Transplant | Reconstruction | Gap recovery |
| --- | --- | --- | --- | --- | --- | --- |
| dry_bean | 1/10 | 0.93 ± 0.00 | 0.93 ± 0.00 | 0.93 ± 0.00 | 0.93 ± 0.00 | 0.50 ± 0.00 |
| wine | 0/10 | stopped: fallback: measured 0.9458333333333333 vs threshold 0.9458333333333333 |  |  |  |  |
| breast_cancer | 2/10 | 0.96 ± 0.03 | 0.93 ± 0.04 | 0.95 ± 0.04 | 0.95 ± 0.04 | 0.49 ± 0.01 |
| digits | 0/10 | stopped: 64 features; the limit is 60. This is a CPU-friendly limit for the demo. |  |  |  |  |

## Limitations

- **Fixed model set.** Every Run trains the same three models: `logreg`, `randforest` and `histgb`. You cannot add or swap models.
- **Tabular classification only.** Dovetail handles rows of numeric features with a class label. It does not do regression, images, text or time series.
- **CPU-only, small data.** The whole experiment runs on a CPU, so datasets have caps on rows and features. Larger datasets are rejected.
- **Four benchmark datasets.** Results cover Dry Bean, wine, breast cancer and digits, each over seeds 0 to 9. That is a small sample, so read the numbers as a demonstration, not a general claim.
- **Demo_Checks can stop a valid dataset.** A Run stops when the fallback or transplant check fails its threshold, and an exact tie counts as a failure. The dataset caps stop a Run before it starts. Digits has 64 features and the `MAX_FEATURES` cap is 60, so all 10 digits Runs stopped at the dataset check.
- **Most benchmark Runs did not complete.** Completed/stopped/errored per dataset: Dry Bean 1/9/0, wine 0/10/0, breast cancer 2/8/0, digits 0/10/0. Wine completed 0/10 Runs because of Demo_Check stops: 8 fallback stops and 2 transplant stops, each with the measured score exactly equal to the threshold. The Results table averages completed Runs only, so Dry Bean rests on one Run and breast cancer on two.

## Future research directions

- **Tie handling in the fallback and transplant Demo_Checks.** Wine and breast cancer stopped mostly on exact ties, and Dry Bean stopped on near-misses, with measured and threshold scores within about 0.002 of each other. Treating a tie as a pass, or adding a tolerance, would stop fewer otherwise valid Runs. This needs a deliberate choice about what the checks should prove.
- **Larger feature and row caps.** Digits is stopped only by the feature cap. Measuring how training time grows would show whether the caps can be raised on a CPU.
- **A configurable model set.** Letting users pick other models as organs would test whether transplant and reconstruction hold beyond `logreg`, `randforest` and `histgb`.
- **More datasets and seeds.** More seeds and datasets would put more completed Runs behind each mean and spread.

## Tests

```sh
cd backend && uv run pytest                 # full suite
cd backend && uv run pytest -m smoke        # full demo through the API
cd frontend && pnpm test && pnpm lint && pnpm typecheck
cd frontend && pnpm exec playwright install chromium && pnpm e2e   # end-to-end
```

`pnpm typecheck` needs the generated `.next/types`, so run `pnpm dev` or `pnpm build` once on a fresh checkout.

## Data attribution

The scenario uses the UCI Dry Bean dataset (CC BY 4.0). See [data/scenario/README.md](data/scenario/README.md) for attribution and source.
