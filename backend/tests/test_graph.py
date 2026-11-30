import copy

import pytest

from dovetail.domain.graph import GraphSpecError, parse_graph_spec, print_graph_spec

DOC = {
    "nodes": [
        {
            "node_id": "src",
            "kind": "Data_Source",
            "inputs": [],
            "outputs": [{"name": "rows", "port_type": "TabularFrame"}],
        },
        {
            "node_id": "prep",
            "kind": "Preprocessor",
            "inputs": [{"name": "rows", "port_type": "TabularFrame"}],
            "outputs": [{"name": "features", "port_type": "FeatureMatrix"}],
        },
        {
            "node_id": "lr",
            "kind": "Organ_Node",
            "organ_id": "logreg",
            "organ_version": 1,
            "inputs": [{"name": "features", "port_type": "FeatureMatrix"}],
            "outputs": [{"name": "proba", "port_type": "ClassProbabilities"}],
        },
    ],
    "edges": [
        {"edge_id": "e2", "source_node": "prep", "source_port": "features",
         "target_node": "lr", "target_port": "features"},
        {"edge_id": "e1", "source_node": "src", "source_port": "rows",
         "target_node": "prep", "target_port": "rows"},
    ],
}


def _paths(doc) -> list[str]:
    with pytest.raises(GraphSpecError) as exc:
        parse_graph_spec(doc)
    return [v.path for v in exc.value.violations]


def test_parse_valid_records_organ_reference():
    spec = parse_graph_spec(DOC)
    lr = next(n for n in spec.nodes if n.node_id == "lr")
    assert (lr.organ_id, lr.organ_version) == ("logreg", 1)


def test_parse_error_reports_json_path():
    doc = copy.deepcopy(DOC)
    doc["nodes"][2]["kind"] = "Brain"
    doc["edges"][0].pop("target_port")
    assert _paths(doc) == ["$.nodes[2].kind", "$.edges[0].target_port"]


def test_unknown_keys_rejected_at_any_level():
    doc = copy.deepcopy(DOC)
    doc["extra"] = 1
    doc["nodes"][0]["outputs"][0]["color"] = "red"
    assert sorted(_paths(doc)) == ["$.extra", "$.nodes[0].outputs[0].color"]


def test_malformed_document_reports_root():
    assert _paths([1, 2]) == ["$"]


def test_print_is_canonical_and_round_trips():
    printed = print_graph_spec(parse_graph_spec(DOC))
    assert [n["node_id"] for n in printed["nodes"]] == ["lr", "prep", "src"]
    assert [e["edge_id"] for e in printed["edges"]] == ["e1", "e2"]
    assert list(printed["nodes"][0]) == sorted(printed["nodes"][0])
    assert "organ_id" not in printed["nodes"][1]
    assert print_graph_spec(parse_graph_spec(printed)) == printed
