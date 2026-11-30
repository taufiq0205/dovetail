"""Trainer: fits the base organs on the Training_Split and registers them (R1.6, R2.1, R2.2, R2.5)."""

import os

import pandas as pd
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from dovetail.domain.organs import OrganMetadata
from dovetail.domain.scenario import Scenario
from dovetail.services.registry import ModelRegistry

MAX_JOBS = 4

# organ_id -> model_family
BASE_ORGANS = {
    "logreg": "logistic_regression",
    "randforest": "random_forest",
    "histgb": "hist_gradient_boosting",
}


def fit_family(model_family: str, X: pd.DataFrame, y: pd.Series, seed: int) -> Pipeline:
    """Fit Pipeline([StandardScaler, estimator]) for one family."""
    n_jobs = min(MAX_JOBS, os.cpu_count() or 1)
    if model_family == "logistic_regression":
        est = LogisticRegression(max_iter=1000, random_state=seed)  # lbfgs: no n_jobs
    elif model_family == "random_forest":
        est = RandomForestClassifier(random_state=seed, n_jobs=n_jobs)
    elif model_family == "hist_gradient_boosting":
        est = HistGradientBoostingClassifier(random_state=seed)  # no n_jobs param
    else:
        raise ValueError(f"Unknown model family: {model_family}")
    return Pipeline([("scaler", StandardScaler()), ("est", est)]).fit(X, y)


class Trainer:
    def __init__(self, registry: ModelRegistry) -> None:
        self._registry = registry

    def train_base_organs(self, scenario: Scenario) -> list[OrganMetadata]:
        cfg = scenario.config
        train = scenario.splits["train"]
        X, y = train[cfg.feature_columns], train[cfg.label_column]
        registered = []
        for organ_id, family in BASE_ORGANS.items():
            pipe = fit_family(family, X, y, cfg.random_seed)
            meta = OrganMetadata(
                organ_id=organ_id,
                version=0,  # the registry assigns the real version
                model_family=family,
                feature_schema=list(cfg.feature_columns),
                class_ordering=[str(c) for c in pipe[-1].classes_],
                artifact_location="",  # the registry assigns the location
                availability="available",
            )
            registered.append(self._registry.register(pipe, meta))
        return registered
