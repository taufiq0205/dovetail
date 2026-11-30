"""Load a scenario config and its local CSV into split DataFrames (R1)."""

import json
import math
from pathlib import Path

import pandas as pd
from pydantic import ValidationError

from dovetail.domain.scenario import (
    SPLIT_NAMES,
    Scenario,
    ScenarioConfig,
    ScenarioConfigError,
    partition_rows,
)


def load_scenario(config_path: Path, data_dir: Path) -> Scenario:
    try:
        raw = json.loads(Path(config_path).read_text())
    except (OSError, ValueError) as exc:
        raise ScenarioConfigError("config_path") from exc
    try:
        config = ScenarioConfig.model_validate(raw)
    except ValidationError as exc:
        raise ScenarioConfigError(str(exc.errors()[0]["loc"][0])) from exc

    props = config.split_proportions
    if set(props) != set(SPLIT_NAMES) or not math.isclose(
        sum(props.values()), 1.0, rel_tol=0, abs_tol=1e-9
    ):
        raise ScenarioConfigError("split_proportions")

    csv_path = Path(data_dir) / "scenario" / config.dataset_file
    try:
        df = pd.read_csv(csv_path)
    except (OSError, pd.errors.ParserError) as exc:
        raise ScenarioConfigError("dataset_file") from exc
    if not {*config.feature_columns, config.label_column} <= set(df.columns):
        raise ScenarioConfigError("feature_columns")

    parts = partition_rows(len(df), props, config.random_seed)
    return Scenario(config, {name: df.iloc[idx] for name, idx in parts.items()})
