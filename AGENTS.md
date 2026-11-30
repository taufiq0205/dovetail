# AGENTS.md

## Project objective

Dovetail is a local machine learning workbench where independently trained models act as interchangeable organs. Users assemble a classifier on a React Flow canvas, damage one component, watch the system adapt, transplant a substitute, and reconstruct lost behavior from recorded experience. Training, inference, failures, and recovery run in the FastAPI backend, and the full experiment runs on CPU. The full specification is in `DOVETAIL.md`.

## Git standard practices

- Work on a feature branch and merge through a pull request. Commit directly to `main` only when the owner asks.
- Keep commits small and focused on one change. Do not mix unrelated edits.
- Write commit messages in the imperative mood. Use a subject line of 72 characters or fewer, and add a body that explains why when the reason is not obvious (for example, `Add graph validation for edge types`).
- Run `git status` and `git diff` before each commit. Stage files by name, not with `git add -A` blindly.
- Never commit secrets, `.env` files, model artifacts, datasets, or build output. Add them to `.gitignore`.
- Run tests and linters before pushing. Do not push a broken `main`.
- Pull with rebase (`git pull --rebase`) before pushing.
- Never force push to `main`. Never rewrite history that others have pulled.
- Do not use destructive commands (`reset --hard`, `clean -fd`) without explicit approval.
