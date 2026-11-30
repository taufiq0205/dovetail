from types import SimpleNamespace

from dovetail.domain.graph import parse_graph_spec
from dovetail.domain.validation import validate_graph


class Reg:
    def lookup(self, organ_id, version):
        if organ_id == "lr":
            return SimpleNamespace(feature_schema=["a", "b"], class_ordering=["0", "1"])
        return None


def _node(nid, kind, inputs=(), outputs=(), **kw):
    return {
        "node_id": nid,
        "kind": kind,
        "inputs": [{"name": n, "port_type": t} for n, t in inputs],
        "outputs": [{"name": n, "port_type": t} for n, t in outputs],
        **kw,
    }


def _edge(eid, s, sp, t, tp):
    return dict(edge_id=eid, source_node=s, source_port=sp, target_node=t, target_port=tp)


def test_valid_then_each_error_code_in_order():
    ok = parse_graph_spec({
        "nodes": [
            _node("p", "Preprocessor", outputs=[("o", "FeatureMatrix")]),
            _node("m", "Organ_Node", [("i", "FeatureMatrix")], [("o", "ClassProbabilities")],
                  organ_id="lr", organ_version=1),
        ],
        "edges": [_edge("e1", "p", "o", "m", "i")],
    })
    assert validate_graph(ok, Reg(), ["a", "b"]).accepted

    bad = parse_graph_spec({
        "nodes": [
            _node("x", "Combiner", [("i", "ClassProbabilities")], [("o", "ClassProbabilities")]),
            _node("y", "Combiner", [("i", "FeatureMatrix")], [("o", "ClassProbabilities")]),
            _node("m", "Organ_Node", [("i", "FeatureMatrix")], [("o", "ClassProbabilities")],
                  organ_id="nope", organ_version=1),
        ],
        "edges": [_edge("e1", "x", "o", "y", "i"), _edge("e2", "y", "o", "x", "i")],
    })
    r = validate_graph(bad, Reg(), ["a", "b"])
    assert [e.code for e in r.errors] == [
        "UNCONNECTED_PORT", "PORT_TYPE_MISMATCH", "MISSING_ORGAN", "CYCLE",
    ]
    assert r.errors[1].edge_id == "e1" and "FeatureMatrix" in r.errors[1].detail
    assert r.errors[3].node_ids == ("x", "y")
    assert validate_graph(bad, Reg(), ["a", "b"]) == r

    fm = parse_graph_spec({
        "nodes": [_node("m", "Organ_Node", outputs=[], organ_id="lr", organ_version=1)],
        "edges": [],
    })
    r = validate_graph(fm, Reg(), ["a", "c"])
    assert r.errors[0].code == "FEATURE_SCHEMA_MISMATCH" and r.errors[0].detail == "b, c"
