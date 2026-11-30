import pytest
from sklearn.dummy import DummyClassifier

from dovetail.domain.organs import ArtifactUnavailableError, OrganMetadata
from dovetail.services.failure_injector import FailureInjector
from dovetail.services.registry import ModelRegistry


def _setup(tmp_path):
    reg = ModelRegistry(tmp_path)
    meta = reg.register(DummyClassifier().fit([[0], [1]], [0, 1]), OrganMetadata(
        organ_id="o", version=1, model_family="dummy", feature_schema=["a"],
        class_ordering=["0", "1"], artifact_location="", availability="available"))
    events = []
    return reg, meta, events, FailureInjector(tmp_path, reg, events.append, lambda: "rev1")


def test_disable_and_restore_node(tmp_path):
    _, _, events, inj = _setup(tmp_path)
    inj.disable_node("n1", "o")
    assert inj.is_disabled("n1")
    inj.restore_node("n1", "o")
    assert not inj.is_disabled("n1")
    assert [e.event_type for e in events] == ["injection", "injection"]
    assert events[0].node_ids == ["n1"] and events[0].payload["organ_id"] == "o"


def test_artifact_quarantine_roundtrip(tmp_path):
    reg, meta, events, inj = _setup(tmp_path)
    inj.make_artifact_unavailable("o", 1, node_id="n1")
    assert not (tmp_path / meta.artifact_location).exists()
    assert (tmp_path / "quarantine" / "o" / "1" / "model.joblib").is_file()
    assert reg.get_meta("o", 1).availability == "unavailable"
    with pytest.raises(ArtifactUnavailableError):
        reg.load_estimator("o", 1)
    inj.restore_artifact("o", 1, node_id="n1")
    assert reg.get_meta("o", 1).availability == "available"
    reg.load_estimator("o", 1)
    assert events[0].node_ids == ["n1"] and events[0].payload["organ_id"] == "o"
