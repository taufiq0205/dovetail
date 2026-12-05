# AGENTS.md

## Project objective

Dovetail is a local machine learning workbench where independently trained models act as interchangeable organs. Users assemble a classifier on a React Flow canvas, damage one component, watch the system adapt, transplant a substitute, and reconstruct lost behavior from recorded experience. Training, inference, failures, and recovery run in the FastAPI backend, and the full experiment runs on CPU. The full specification is in `DOVETAIL.md`.

## Git standard practices

- Work on a feature branch and merge through a pull request. Commit directly to `main` only when the owner asks.
- Create a new branch for every major task (1, 2, 3, and so on) and for every bug fix.
- When a task is finished, commit to its task branch, open a pull request into `main`, then ask the user to approve the PR.
- After the PR is merged, delete the task branch (local and remote), check out `main`, and pull to refresh the local `main`.
- Keep commits small and focused on one change. Do not mix unrelated edits.
- Write commit messages in the imperative mood. Use a subject line of 72 characters or fewer, and add a body that explains why when the reason is not obvious (for example, `Add graph validation for edge types`).
- Run `git status` and `git diff` before each commit. Stage files by name, not with `git add -A` blindly.
- Never commit secrets, `.env` files, model artifacts, datasets, or build output. Add them to `.gitignore`.
- Run tests and linters before pushing. Do not push a broken `main`.
- Pull with rebase (`git pull --rebase`) before pushing.
- Never force push to `main`. Never rewrite history that others have pulled.
- Do not use destructive commands (`reset --hard`, `clean -fd`) without explicit approval.

## Repository layout

- `backend/src/dovetail/`: FastAPI app. `domain/` holds pure logic (graph, combiner, adapter, dataset checks and presets), `services/` the use cases (demo runner, trainer, transplant, reconstruction, scenario swap), `infra/` the SQLite and file stores, `api/` the routers and event stream. Keep dependencies pointing inward: `api` and `infra` depend on `services` and `domain`, never the reverse.
- `frontend/src/`: Next.js app. `components/` (canvas, panels, layout, ui), `hooks/`, and `lib/` (API client, Zustand store, guide copy in `lib/guide.ts`). `frontend/AGENTS.md` has Next.js rules that apply to all frontend work.
- `data/scenario/`: the bundled Dry Bean scenario. Never write to it. Uploaded datasets go to `data/custom/`, which is gitignored.
- `backend/src/dovetail/benchmark/`: the `dovetail-bench` CLI. It calls `DemoRunner` over four datasets and seeds 0 to 9.
- `docs/`: `benchmark_results.md` and `.json` (generated, quote numbers from them), `images/` (generated screenshots), `archive/` (old handoff notes).
- `.kiro/specs/`: requirements, design and task lists per feature. Update task status there when a task is done.

## Commands

```sh
cd backend && uv sync && uv run dovetail-api       # API on http://127.0.0.1:8000
cd backend && uv run pytest                        # full suite, about 5 to 9 minutes
cd backend && uv run pytest -m smoke               # full demo through the API
cd frontend && pnpm install && pnpm dev            # UI on http://localhost:3000
cd frontend && pnpm test && pnpm lint && pnpm typecheck
cd backend && uv run dovetail-bench --out ../docs   # regenerate docs/benchmark_results.*
cd frontend && pnpm screenshots                    # regenerate docs/images/*.png (Playwright)
```

- Run the app against a throwaway data directory: `DOVETAIL_DATA_DIR=$(mktemp -d) uv run dovetail-api`. Copy `data/scenario` into it first. Uploading a dataset wipes models, revisions and history in the active data directory.
- Other environment variables: `DOVETAIL_HOST`, `DOVETAIL_PORT`, `DOVETAIL_FRONTEND_ORIGIN`, `NEXT_PUBLIC_API_URL`. `DOVETAIL_DISTILLATION_COMPARE=1` makes the demo also train a hard-label student and report it next to the soft-label one.
- `pnpm typecheck` needs the generated `.next/types` (run `pnpm dev` or `pnpm build` once on a fresh checkout), or it fails on `LayoutProps`.
- Running `pnpm` can rewrite `packageManager` in `frontend/package.json` and `pnpm-lock.yaml`. Do not commit that change unless it is the task.

## Working conventions

- Match the existing code before adding abstractions. Keep changes small and finish the callers, tests and fixtures they touch.
- Do not add a dependency for a few lines of code. Add backend dependencies with `uv add` so `uv.lock` stays in sync.
- Validate input at trust boundaries. Uploaded data returns a 4xx with a plain message, never a bare 500.
- Frontend copy for beginners (stage captions, explainers, presenter notes, panel descriptions) lives in `frontend/src/lib/guide.ts` or `lib/dataset-copy.ts`. Keep it plain and free of hard-coded scores: numbers come from the run.
- Guidance must not block the canvas. Use inline text, tooltips and side panels, not modals or tours.
- Respect `prefers-reduced-motion` for any animation and keep controls keyboard accessible.
- The demo always trains `logreg`, `randforest` and `histgb`, and its checks can stop a valid dataset with a 409. Report that outcome to the user instead of loosening a threshold.
- Ask before running anything that publishes or deletes: push, pull request creation and merge, branch deletion, and dataset swaps on a data directory the user cares about.
