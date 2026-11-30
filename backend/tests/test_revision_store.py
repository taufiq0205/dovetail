import pytest
from dovetail.domain.graph import GraphSpec
from dovetail.infra.revision_store import RevisionStore
def test_monotonic_ids_roundtrip_and_restart(tmp_path):
    s = RevisionStore(tmp_path)
    spec = GraphSpec(nodes=[], edges=[])
    assert [s.add(spec), s.add(spec)] == ["rev-0001", "rev-0002"]
    s2 = RevisionStore(tmp_path)  # restart re-reads disk
    assert s2.list_ids() == ["rev-0001", "rev-0002"]
    assert s2.get("rev-0002") == spec
    assert s2.add(spec) == "rev-0003"
def test_get_unknown_or_malicious_id_raises(tmp_path):
    s = RevisionStore(tmp_path)
    for bad in ("rev-0009", "../x"):
        with pytest.raises(KeyError):
            s.get(bad)
