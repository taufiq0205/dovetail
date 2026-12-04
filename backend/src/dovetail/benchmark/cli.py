"""Benchmark runs: one DemoRunner pass per dataset and seed, in a throwaway data directory."""
from __future__ import annotations

import argparse
import json
import platform
import shutil
import statistics
import tempfile
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Literal
import sklearn

from dovetail.api.state import AppState
from dovetail.benchmark.datasets import (
    DATASETS, DEFAULT_SEEDS, BenchmarkDataset, materialise,
)
from dovetail.services.demo import DemoCheckFailure, DemoRunner, StepResult

# backend/src/dovetail/benchmark/cli.py -> repository root is parents[4]
SCENARIO_SOURCE = Path(__file__).resolve().parents[4] / "data" / "scenario"


@dataclass
class StageScores:
    baseline: float
    degraded: float  # fallback stage primary metric
    transplant: float
    reconstruction: float
    gap_recovery: float


@dataclass
class RunRecord:
    dataset: str
    seed: int
    status: Literal["completed", "stopped", "errored"]
    metric: str | None = None  # primary_metric name for completed runs
    scores: StageScores | None = None
    reason: str | None = None


def stage_scores(steps: list[StepResult]) -> StageScores:
    recon = steps[4]
    return StageScores(
        baseline=steps[0].primary_metric,
        degraded=steps[2].primary_metric,
        transplant=steps[3].primary_metric,
        reconstruction=recon.primary_metric,
        gap_recovery=recon.detail["gap_recovery"],
    )


def run_one(dataset: BenchmarkDataset, seed: int,
            scenario_source: Path = SCENARIO_SOURCE) -> RunRecord:
    scratch = Path(tempfile.mkdtemp(prefix="dovetail-bench-"))
    state: AppState | None = None
    try:
        reason = materialise(dataset, seed, scratch / "scenario", scenario_source)
        if reason is not None:  # failed the dataset check; no AppState is built
            return RunRecord(dataset.name, seed, "stopped", reason=reason)
        state = AppState.create(scratch)
        steps = DemoRunner(state).run()
        return RunRecord(dataset.name, seed, "completed",
                         metric=state.ensure_scenario().config.primary_metric,
                         scores=stage_scores(steps))
    except DemoCheckFailure as exc:
        return RunRecord(dataset.name, seed, "stopped", reason=str(exc))
    except Exception as exc:  # noqa: BLE001 - recorded so the session continues
        return RunRecord(dataset.name, seed, "errored",
                         reason=f"{type(exc).__name__}: {exc}")
    finally:
        if state is not None:
            state.history.close()  # release the sqlite handle before removal
        shutil.rmtree(scratch, ignore_errors=True)


_COLUMNS = ("baseline", "degraded", "transplant", "reconstruction", "gap_recovery")
_HEADERS = ("Baseline", "Degraded", "Transplant", "Reconstruction", "Gap recovery")


def _command(args: argparse.Namespace, explicit: bool) -> str:
    parts = ["dovetail-bench"]
    if explicit:
        parts += [f"--dataset {d}" for d in dict.fromkeys(args.dataset or [])]
        parts += [f"--seed {x}" for x in dict.fromkeys(args.seed or [])]
    parts.append(f"--out {args.out}")
    return " ".join(parts)


def _markdown(names: list[str], runs: list[RunRecord]) -> str:
    lines = ["# Benchmark results", "",
             "Mean ± population standard deviation over completed Runs only.", "",
             "| Dataset | Runs | " + " | ".join(_HEADERS) + " |",
             "| --- | --- | " + " | ".join("---" for _ in _HEADERS) + " |"]
    stops: list[str] = []
    for name in names:
        mine = [r for r in runs if r.dataset == name]
        done = [r for r in mine if r.scores]
        count = f"{len(done)}/{len(mine)}"
        if done:
            cells = []
            for col in _COLUMNS:
                vals = [getattr(r.scores, col) for r in done]
                cells.append(f"{statistics.mean(vals):.2f} ± {statistics.pstdev(vals):.2f}")
        else:
            first = next((r.reason for r in mine if r.reason), "no runs")
            cells = [f"stopped: {first}"] + [""] * (len(_COLUMNS) - 1)
        lines.append(f"| {name} | {count} | " + " | ".join(cells) + " |")
        stops += [f"- {name} seed {r.seed} ({r.status}): {r.reason}"
                  for r in mine if r.status != "completed"]
    if stops:
        lines += ["", "## Stopped and errored runs", "", *stops]
    return "\n".join(lines) + "\n"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(prog="dovetail-bench", description=__doc__)
    parser.add_argument("--dataset", action="append", choices=list(DATASETS),
                        help="repeatable; default all four")
    parser.add_argument("--seed", action="append", type=int,
                        help="repeatable; default 0 through 9")
    parser.add_argument("--out", required=True, type=Path, help="output directory")
    args = parser.parse_args(argv)
    explicit = bool(args.dataset or args.seed)
    names = list(dict.fromkeys(args.dataset or DATASETS))  # repeats collapse
    seeds = list(dict.fromkeys(args.seed or DEFAULT_SEEDS))
    try:
        runs = [run_one(DATASETS[n], s) for n in names for s in seeds]
        for n in names:
            mine = [r for r in runs if r.dataset == n]
            counts = {k: sum(r.status == k for r in mine)
                      for k in ("completed", "stopped", "errored")}
            print(f"{n}: {counts['completed']} completed, "
                  f"{counts['stopped']} stopped, {counts['errored']} errored")
        for r in runs:
            if r.status != "completed":
                print(f"{r.status}: {r.dataset} seed {r.seed}: {r.reason}")
        args.out.mkdir(parents=True, exist_ok=True)
        payload = {
            "command": _command(args, explicit),
            "seeds": seeds,
            "versions": {"python": platform.python_version(),
                         "scikit_learn": sklearn.__version__},
            "runs": [{k: v for k, v in asdict(r).items() if v is not None} for r in runs],
        }
        (args.out / "benchmark_results.json").write_text(json.dumps(payload, indent=2) + "\n")
        (args.out / "benchmark_results.md").write_text(_markdown(names, runs))
    except OSError as exc:
        print(f"dovetail-bench: {exc}")
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
