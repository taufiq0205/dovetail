"""Organ metadata and registry errors (R2, R8.2-8.3)."""

from typing import Literal

from pydantic import BaseModel


class ArtifactUnavailableError(Exception):
    """Raised when an organ artifact is marked unavailable or its file is missing."""

    def __init__(self, organ_id: str, version: int) -> None:
        super().__init__(f"Artifact unavailable: {organ_id} v{version}")
        self.organ_id = organ_id
        self.version = version


class OrganMetadata(BaseModel):
    organ_id: str
    version: int
    model_family: (
        str  # logistic_regression | random_forest | hist_gradient_boosting | ...
    )
    feature_schema: list[str]  # ordered feature names
    class_ordering: list[str]  # ordered class labels
    artifact_location: str  # relative to the data dir
    availability: Literal["available", "unavailable"]
