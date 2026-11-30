# Feature: dovetail-mvp, Property 08: Graph spec round-trip
"""Validates: Requirements 3.1, 3.3, 3.4"""
import json

from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.graph import parse_graph_spec, print_graph_spec

ident = st.text(alphabet="abcdefghijklmnopqrstuvwxyz0-9_", min_size=1, max_size=8)
port = st.fixed_dictionaries(
    {
        "name": ident,
        "port_type": st.sampled_from(
            ["TabularFrame", "FeatureMatrix", "ClassProbabilities", "ClassPredictions"]
        ),
    }
)


@st.composite
def node(draw):
    d = {
        "node_id": draw(ident),
        "kind": draw(
            st.sampled_from(["Data_Source", "Preprocessor", "Organ_Node", "Combiner", "Output"])
        ),
        "inputs": draw(st.lists(port, max_size=3)),
        "outputs": draw(st.lists(port, max_size=3)),
    }
    if d["kind"] == "Organ_Node":
        d["organ_id"] = draw(ident)
        d["organ_version"] = draw(st.integers(1, 20))
    return d


edge = st.fixed_dictionaries(
    {
        "edge_id": ident,
        "source_node": ident,
        "source_port": ident,
        "target_node": ident,
        "target_port": ident,
    }
)

graph_doc = st.fixed_dictionaries(
    {"nodes": st.lists(node(), max_size=6), "edges": st.lists(edge, max_size=6)}
)


@settings(max_examples=100, deadline=None)
@given(graph_doc)
def test_print_parse_print_is_identical(doc):
    first = print_graph_spec(parse_graph_spec(doc))
    second = print_graph_spec(parse_graph_spec(json.loads(json.dumps(first))))
    assert first == second
