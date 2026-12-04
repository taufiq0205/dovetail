# Dovetail

A local machine learning workbench where independently trained models act as interchangeable organs. Assemble a classifier on a React Flow canvas, damage one component, watch the system adapt, transplant a substitute, and reconstruct lost behavior from recorded experience. Everything runs on CPU.

Built for the Kiroween hackathon (Frankenstein category). The full specification is in [DOVETAIL.md](DOVETAIL.md).

## Status

The MVP and the hackathon demo upgrade are complete and merged. Specs and task lists are in `.kiro/specs/dovetail-mvp/` and `.kiro/specs/hackathon-demo-upgrade/`.

- **Assemble and run:** build a classifier graph on the canvas and run real predictions on the Dry Bean data.
- **Injure and adapt:** disable an organ and the controller routes through the surviving ones.
- **Transplant:** swap in a separately trained classifier after a compatibility check and evaluation.
- **Reconstruct:** train a student from recorded history and measure agreement and gap recovery. Set `DOVETAIL_DISTILLATION_COMPARE=1` to also compare a soft-label and a hard-label student.
- **Step-through demo:** the **Step demo** button names the next stage ("Next: Failure") and walks Baseline, Failure, Fallback, Transplant and Reconstruction one at a time, with a plain-language caption and a "What's this?" explainer for each. **Run demo** plays all five stages in a few seconds. After the last stage the button becomes **Start again**.
- **Compare repairs:** the Recovery card and Run comparison show baseline, degraded, transplanted and reconstructed scores, plus held-out example predictions from the original and the student side by side.
- **Presenter mode:** **Actions → Presenter mode** adds a top-center badge, Space or → to advance, ← or R to reset, and a notes strip with a short story for the current stage and a two-minute timer.
- **Use different dataset:** **Actions → Use different dataset** lists the limits, four tested public datasets, and a CSV upload with plain-language checks.

## Demo

Follow [DEMO_GUIDE.md](DEMO_GUIDE.md) for setup, the stage-by-stage walkthrough, and replay. For a live presentation, turn on Presenter mode and press Space for each stage.

## Stack

- **Backend:** Python 3.12+, FastAPI, NetworkX, scikit-learn, SQLite. Managed with [uv](https://docs.astral.sh/uv/).
- **Frontend:** Next.js, TypeScript, React Flow, Tailwind CSS, shadcn/ui, Recharts. Managed with [pnpm](https://pnpm.io/).

## Getting started

Backend (http://127.0.0.1:8000):

```sh
cd backend
uv sync
uv run dovetail-api
```

Frontend (http://localhost:3000):

```sh
cd frontend
pnpm install
pnpm dev
```

Set `DOVETAIL_DATA_DIR` to change the backend data directory (use a throwaway one for demos, since switching datasets resets its state) and `NEXT_PUBLIC_API_URL` to point the frontend at a different API URL. `pnpm typecheck` needs the generated `.next/types`, so run `pnpm dev` or `pnpm build` once on a fresh checkout.

To run the demo on your own CSV, use **Actions → Use different dataset** or follow [BRING_YOUR_OWN_DATASET.md](BRING_YOUR_OWN_DATASET.md). The demo always trains three fixed models and its checks can stop a valid dataset, so start with one of the tested datasets in that guide.

## Running locally
Same commands on macOS, Linux, and Windows. The API binds to `127.0.0.1` by default.
```sh
cd backend && uv sync && uv run dovetail-api   # API on http://127.0.0.1:8000
cd backend && uv run pytest -m smoke           # smoke suite: full demo via the API, CPU only
cd frontend && pnpm install && pnpm dev        # UI on http://localhost:3000
cd frontend && pnpm test                       # unit tests
cd frontend && pnpm exec playwright install chromium && pnpm e2e   # end-to-end tests
```
## Tests

```sh
cd backend && uv run pytest
cd frontend && pnpm test
```

End-to-end tests use Playwright: run `pnpm exec playwright install chromium` once, then `pnpm e2e`.

## Data

The scenario uses the UCI Dry Bean dataset (CC BY 4.0). See [data/scenario/README.md](data/scenario/README.md) for attribution and source.
