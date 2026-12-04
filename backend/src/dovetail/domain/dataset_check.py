"""Pure pre-flight check of a user CSV against what the demo's models and splits need."""
import math

import numpy as np
import pandas as pd
from pydantic import BaseModel
from pandas.api.types import is_numeric_dtype

from dovetail.domain.scenario import partition_rows

# CPU-friendly limits; 178 rows is the smallest file verified to run (BRING_YOUR_OWN_DATASET.md).
MIN_ROWS, MAX_ROWS, MAX_FEATURES, MIN_CLASSES = 178, 20_000, 60, 2
SMALL_CLASS_ROWS = 10  # a warning: tiny classes can vanish from a split, but only some do
MAX_MIN_HISTORY = 500
DEFAULT_SEED = 42
DEFAULT_SPLITS = {"train": 0.5, "validation": 0.1, "test": 0.2, "history": 0.2}
LIMIT_NOTE = "This is a CPU-friendly limit for the demo."


class Issue(BaseModel):
    code: str
    message: str


class DatasetReport(BaseModel):
    ok: bool
    errors: list[Issue]
    warnings: list[Issue]
    rows: int
    feature_count: int
    feature_columns: list[str]
    classes: list[str]
    class_counts: dict[str, int]


def default_min_history(rows: int, history_share: float = DEFAULT_SPLITS["history"]) -> int:
    """About half of the history split, capped so large files are not over-demanding."""
    return min(MAX_MIN_HISTORY, max(1, math.floor(history_share * rows * 0.5)))


def check_dataset(
    df: pd.DataFrame,
    label_column: str,
    feature_columns: list[str] | None = None,
    *,
    min_history_records: int | None = None,
    seed: int = DEFAULT_SEED,
    proportions: dict[str, float] = DEFAULT_SPLITS,
) -> DatasetReport:
    errors: list[Issue] = []
    warnings: list[Issue] = []
    rows = len(df)

    def err(code: str, message: str) -> None:
        errors.append(Issue(code=code, message=message))

    def report(features: list[str], counts: dict[str, int]) -> DatasetReport:
        return DatasetReport(ok=not errors, errors=errors, warnings=warnings, rows=rows,
                             feature_count=len(features), feature_columns=features,
                             classes=list(counts), class_counts=counts)

    if label_column not in df.columns:
        err("label_missing", f"label column `{label_column}` is not in the file; "
            f"columns found: {', '.join(map(str, df.columns[:10]))}")
        return report([], {})

    names = [c for c in df.columns if c != label_column] if feature_columns is None \
        else list(dict.fromkeys(feature_columns))
    if label_column in names:
        err("label_in_features", f"label column `{label_column}` cannot also be a feature")
    for c in (c for c in names if c not in df.columns):
        err("feature_missing", f"feature column `{c}` is not in the file")
    features = [c for c in names if c in df.columns and c != label_column]

    for c in features:
        col = df[c]
        if not is_numeric_dtype(col):
            err("feature_not_numeric", f"column `{c}` has text; convert it to numbers or leave it out")
        elif col.isna().any():
            err("feature_empty_cells", f"column `{c}` has {int(col.isna().sum())} empty cells; "
                "fill them or delete those rows")
        elif np.isinf(col.to_numpy(dtype=float)).any():
            err("feature_not_finite", f"column `{c}` has infinite values; fix or remove them")
    if not features:
        err("no_features", "no feature columns to learn from")
    if len(features) > MAX_FEATURES:
        err("too_many_features", f"{len(features)} features; the limit is {MAX_FEATURES}. {LIMIT_NOTE}")
    if rows < MIN_ROWS:
        err("too_few_rows", f"{rows} rows; at least {MIN_ROWS} are needed "
            "(the smallest file verified to work)")
    if rows > MAX_ROWS:
        err("too_many_rows", f"{rows} rows; the limit is {MAX_ROWS}. {LIMIT_NOTE}")

    labels = df[label_column]
    empty = int(labels.isna().sum())
    if empty:
        err("label_empty_cells", f"label column `{label_column}` has {empty} empty cells; "
            "delete those rows")
    counts = {str(k): int(v) for k, v in sorted(labels.dropna().astype(str).value_counts().items())}
    if len(counts) < MIN_CLASSES:
        err("too_few_classes", f"{len(counts)} class in `{label_column}`; at least {MIN_CLASSES} are needed")

    for name, n in counts.items():
        if n < SMALL_CLASS_ROWS:
            warnings.append(Issue(code="small_class", message=f"class `{name}` has only {n} rows; "
                                  "it may be missing from some splits"))

    if rows and len(counts) >= MIN_CLASSES:  # splits are one seeded shuffle, not stratified
        parts = partition_rows(rows, proportions, seed)
        labelled = labels.astype(str).where(labels.notna())
        present = {s: set(labelled.iloc[idx].dropna()) for s, idx in parts.items()}
        for name in counts:
            for split in ("train", "test"):
                if name not in present[split]:
                    err("class_missing_from_split", f"class `{name}` ({counts[name]} rows) does not "
                        f"land in the {split} split; add rows or remove the class")
            for split in ("validation", "history"):
                if name not in present[split]:
                    warnings.append(Issue(code="class_missing_from_split", message=(
                        f"class `{name}` does not land in the {split} split")))
        need = default_min_history(rows) if min_history_records is None else min_history_records
        if len(parts["history"]) < need:
            err("history_too_small", f"the history split has {len(parts['history'])} rows but the "
                f"demo needs {need} to rebuild the lost model")
    return report(features, counts)
