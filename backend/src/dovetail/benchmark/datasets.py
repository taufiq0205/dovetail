"""Benchmark datasets and their scratch scenario directories."""
from __future__ import annotations

import json
import shutil
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
from sklearn.datasets import load_breast_cancer, load_digits, load_wine

from dovetail.domain.dataset_check import check_dataset
from dovetail.services.scenario_swap import build_config

LABEL = "label"  # sklearn target column is renamed to this before the check
DEFAULT_SEEDS: tuple[int, ...] = tuple(range(10))


@dataclass(frozen=True)
class BenchmarkDataset:
    name: str
    load: Callable[[], pd.DataFrame] | None  # None: Dry Bean is copied from disk


def _sklearn(loader: Callable[..., object]) -> Callable[[], pd.DataFrame]:
    def load() -> pd.DataFrame:
        frame = loader(as_frame=True).frame  # type: ignore[attr-defined]
        return frame.rename(columns={"target": LABEL})
    return load


DATASETS: dict[str, BenchmarkDataset] = {
    d.name: d for d in (
        BenchmarkDataset("dry_bean", None),
        BenchmarkDataset("wine", _sklearn(load_wine)),
        BenchmarkDataset("breast_cancer", _sklearn(load_breast_cancer)),
        BenchmarkDataset("digits", _sklearn(load_digits)),
    )
}


def materialise(dataset: BenchmarkDataset, seed: int, scenario_dir: Path,
                scenario_source: Path) -> str | None:
    """Write dataset.csv and scenario_config.json into scenario_dir.

    Returns the first dataset-check error message when the check fails, else None.
    scenario_source is only read.
    """
    if dataset.load is None:
        shutil.copytree(scenario_source, scenario_dir, dirs_exist_ok=True)
        cfg = json.loads((scenario_dir / "scenario_config.json").read_text())
    else:
        frame = dataset.load()
        report = check_dataset(frame, label_column=LABEL)
        if not report.ok:
            return report.errors[0].message
        scenario_dir.mkdir(parents=True, exist_ok=True)
        frame.to_csv(scenario_dir / "dataset.csv", index=False)
        cfg = build_config(dataset.name, LABEL, report.feature_columns, report.rows)
    cfg["random_seed"] = seed
    (scenario_dir / "scenario_config.json").write_text(json.dumps(cfg, indent=2))
    return None
