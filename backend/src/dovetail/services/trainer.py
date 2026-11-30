"""Trainer: fits the base organs on the Training_Split and registers them (R1.6, R2.1, R2.2, R2.5)."""

import os

import numpy as np
import pandas as pd
from sklearn.ensemble import ExtraTreesClassifier, HistGradientBoostingClassifier, RandomForestClassifier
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
    elif model_family == "extra_trees":
        est = ExtraTreesClassifier(random_state=seed, n_jobs=n_jobs)
    else:
        raise ValueError(f"Unknown model family: {model_family}")
    return Pipeline([("scaler", StandardScaler()), ("est", est)]).fit(X, y)


# Transplant_Candidate choice: ExtraTrees, unless the failed organ already is one.
CANDIDATE_IDS = {"extra_trees": "candidate-extratrees", "random_forest": "candidate-randforest"}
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

    def train_transplant_candidate(self, scenario: Scenario, differ_from: str) -> OrganMetadata:
        """Train a candidate of a different family than `differ_from` (an organ id or family name)
        on a permuted feature column order, so the transplant adapter has work to do (R1.6, R11.6)."""
        cfg = scenario.config
        failed_family = BASE_ORGANS.get(differ_from, differ_from)
        family = "random_forest" if failed_family == "extra_trees" else "extra_trees"
        order = list(np.random.default_rng(cfg.random_seed).permutation(cfg.feature_columns))
        if order == list(cfg.feature_columns):  # guarantee a real permutation
            order = order[1:] + order[:1]
        train = scenario.splits["train"]
        pipe = fit_family(family, train[order], train[cfg.label_column], cfg.random_seed)
        meta = OrganMetadata(
            organ_id=CANDIDATE_IDS[family],
            version=0,
            model_family=family,
            feature_schema=[str(c) for c in order],
            class_ordering=[str(c) for c in pipe[-1].classes_],
            artifact_location="",
            availability="available",
        )
        return self._registry.register(pipe, meta)
