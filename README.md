# Dovetail

A local machine learning workbench where independently trained models act as interchangeable organs. Assemble a classifier on a React Flow canvas, damage one component, watch the system adapt, transplant a substitute, and reconstruct lost behavior from recorded experience. Everything runs on CPU.

Built for the Kiroween hackathon (Frankenstein category). The full specification is in [DOVETAIL.md](DOVETAIL.md).

## Status

Early development. The project scaffold and the Dry Bean scenario data are in place. The graph executor, adaptive controller, and canvas UI are not built yet. Progress is tracked in `.kiro/specs/dovetail-mvp/tasks.md`.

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

Set `DOVETAIL_DATA_DIR` to change the backend data directory and `NEXT_PUBLIC_API_URL` to point the frontend at a different API URL.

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
