"""The four datasets verified end to end with the demo (BRING_YOUR_OWN_DATASET.md), in one place."""
from typing import Literal

from pydantic import BaseModel

BUNDLED_ID = "uci-dry-bean-602"
BUNDLED_NAME = "Dry Bean"
_CONVERT = ("The download is not a ready CSV; convert it with the script in "
            "BRING_YOUR_OWN_DATASET.md, then upload the result.")


class PresetSettings(BaseModel):
    min_history_records: int
    transplant_threshold: float
    primary_metric: Literal["accuracy", "macro_f1"]


class Preset(BaseModel):
    id: str
    name: str
    domain: str
    rows: int
    features: int
    classes: int
    license: str
    download_url: str
    label_column: str
    settings: PresetSettings
    verified_score: float  # baseline score in the settings' primary metric
    notes: list[str]


def _p(id, name, domain, rows, features, classes, uci, label, hist, thr, metric, score, notes):
    return Preset(
        id=id, name=name, domain=domain, rows=rows, features=features, classes=classes,
        license="CC BY 4.0", download_url=f"https://archive.ics.uci.edu/static/public/{uci}.zip",
        label_column=label, verified_score=score, notes=[*notes, _CONVERT],
        settings=PresetSettings(min_history_records=hist, transplant_threshold=thr,
                                primary_metric=metric))


PRESETS: dict[str, Preset] = {p.id: p for p in (
    _p("statlog-heart", "Statlog (Heart)", "Medicine", 270, 13, 2, "145/statlog+heart",
       "disease", 27, 0.8, "macro_f1", 0.792,
       ["Works well: reconstruction wins back the lost accuracy."]),
    _p("yeast", "Yeast", "Biology", 1484, 8, 10, "110/yeast", "site", 148, 0.3, "macro_f1", 0.586,
       ["Reconstruction recovers almost nothing here (gap recovery 0.02).",
        "The transplant threshold is lowered to 0.3; the default 0.8 would reject the replacement."]),
    _p("rice-cammeo-osmancik", "Rice (Cammeo, Osmancik)", "Agriculture", 3810, 7, 2,
       "545/rice+cammeo+and+osmancik", "Class", 381, 0.8, "macro_f1", 0.926,
       ["Works well: reconstruction wins back the lost accuracy."]),
    _p("wine-quality-red", "Wine Quality (red)", "Food chemistry", 1599, 11, 6,
       "186/wine+quality", "quality", 159, 0.5, "accuracy", 0.634,
       ["Reconstruction recovers nothing here (gap recovery 0.0).",
        "Scored with accuracy; with macro-F1 the score is about 0.30."]),
)}


def display_name(dataset_id: str) -> str:
    if dataset_id == BUNDLED_ID:
        return BUNDLED_NAME
    return PRESETS[dataset_id].name if dataset_id in PRESETS else dataset_id
