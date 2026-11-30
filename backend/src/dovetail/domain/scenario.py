"""Scenario configuration and deterministic row partitioning (R1)."""

from dataclasses import dataclass
from typing import Literal

import numpy as np
import pandas as pd
from pydantic import BaseModel

SPLIT_NAMES = ("train", "validation", "test", "history")


class ScenarioConfigError(Exception):
    """Raised when a scenario config field is missing or invalid."""

    def __init__(self, field_name: str) -> None:
        super().__init__(f"Invalid scenario config field: {field_name}")
        self.field_name = field_name


class ScenarioConfig(BaseModel):
    dataset_id: str
    dataset_file: str  # relative to <data_dir>/scenario
    feature_columns: list[str]
    label_column: str
    random_seed: int
    split_proportions: dict[str, float]  # keys: train, validation, test, history
    primary_metric: Literal["accuracy", "macro_f1"]
    transplant_threshold: float
    min_history_records: int
    recovery_threshold: float


@dataclass(frozen=True)
class Scenario:
    config: ScenarioConfig
    splits: dict[str, pd.DataFrame]  # disjoint; each keeps the original row index


def partition_rows(
    n_rows: int, proportions: dict[str, float], seed: int
) -> dict[str, np.ndarray]:
    """One seeded permutation cut into contiguous slices, in `proportions` order.

    Slice boundaries are round(cumulative proportion * n_rows); the last slice
    ends at n_rows, so the splits are disjoint and cover every row.
    """
    if n_rows < 0:
        raise ValueError(f"n_rows must be >= 0, got {n_rows}")
    order = np.random.default_rng(seed).permutation(n_rows)
    cuts = np.round(np.cumsum(list(proportions.values())) * n_rows).astype(int)
    cuts[-1] = n_rows
    starts = np.concatenate(([0], cuts[:-1]))
    return {
        name: order[s:e] for name, s, e in zip(proportions, starts, cuts, strict=True)
    }
