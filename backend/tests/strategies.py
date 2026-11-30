"""Hypothesis strategies for Graph_Specs: valid graphs plus one mutator per defect.

Valid shape: Data_Source -> Preprocessor -> N Organ_Nodes -> Combiner -> Output.
Validate against `fakes.default_registry()` with `fakes.FEATURE_SCHEMA`.
"""

from hypothesis import strategies as st

from dovetail.domain.graph import EdgeSpec, GraphSpec, NodeContract, Port

MAX_ORGANS = 4
TF, FM, CP = "TabularFrame", "FeatureMatrix", "ClassProbabilities"


def _node(node_id, kind, inputs=(), outputs=(), **kw) -> NodeContract:
    return NodeContract(
        node_id=node_id,
        kind=kind,
        inputs=[Port(name=n, port_type=t) for n, t in inputs],
        outputs=[Port(name=n, port_type=t) for n, t in outputs],
        **kw,
    )


def _edge(eid, src, sp, dst, dp) -> EdgeSpec:
    return EdgeSpec(
        edge_id=eid, source_node=src, source_port=sp, target_node=dst, target_port=dp
    )


def build_graph(n_organs: int) -> GraphSpec:
    organs = [
        _node(f"organ_{i}", "Organ_Node", [("in", FM)], [("out", CP)],
              organ_id=f"organ_{i}", organ_version=1)
        for i in range(n_organs)
    ]
    nodes = [
        _node("source", "Data_Source", outputs=[("out", TF)]),
        _node("prep", "Preprocessor", [("in", TF)], [("out", FM)]),
        *organs,
        _node("combiner", "Combiner", [(f"in_{i}", CP) for i in range(n_organs)],
              [("out", CP)]),
        _node("output", "Output", [("in", CP)]),
    ]
    edges = [
        _edge("e_src", "source", "out", "prep", "in"),
        *(_edge(f"e_prep_{i}", "prep", "out", f"organ_{i}", "in") for i in range(n_organs)),
        *(_edge(f"e_comb_{i}", f"organ_{i}", "out", "combiner", f"in_{i}")
          for i in range(n_organs)),
        _edge("e_out", "combiner", "out", "output", "in"),
    ]
    return GraphSpec(nodes=nodes, edges=edges)


@st.composite
def graph_specs(draw, min_organs: int = 1, max_organs: int = MAX_ORGANS) -> GraphSpec:
    return build_graph(draw(st.integers(min_organs, max_organs)))


def _map_node(spec: GraphSpec, node_id: str, fn) -> GraphSpec:
    return spec.model_copy(
        update={"nodes": [fn(n) if n.node_id == node_id else n for n in spec.nodes]}
    )


# Each mutator takes a valid spec and the index of an organ in it.
# Expected validate_graph error code in the comment.


def mutate_type_mismatch(spec: GraphSpec, i: int) -> GraphSpec:
    """PORT_TYPE_MISMATCH: organ input declares ClassProbabilities, edge sends FeatureMatrix."""
    return _map_node(
        spec, f"organ_{i}",
        lambda n: n.model_copy(update={"inputs": [Port(name="in", port_type=CP)]}),
    )


def mutate_back_edge(spec: GraphSpec, i: int) -> GraphSpec:
    """CYCLE: Combiner output feeds back into its own input (type-correct, so only CYCLE)."""
    back = _edge("e_back", "combiner", "out", "combiner", f"in_{i}")
    return spec.model_copy(update={"edges": [*spec.edges, back]})


def mutate_missing_organ(spec: GraphSpec, i: int) -> GraphSpec:
    """MISSING_ORGAN: organ reference absent from the registry."""
    return _map_node(
        spec, f"organ_{i}", lambda n: n.model_copy(update={"organ_id": "missing_organ"})
    )


def mutate_schema_mismatch(spec: GraphSpec, i: int) -> GraphSpec:
    """FEATURE_SCHEMA_MISMATCH: organ points at `stale_organ`, whose schema differs."""
    return _map_node(
        spec, f"organ_{i}", lambda n: n.model_copy(update={"organ_id": "stale_organ"})
    )


def mutate_dropped_edge(spec: GraphSpec, i: int) -> GraphSpec:
    """UNCONNECTED_PORT: remove the edge feeding organ_i's input."""
    return spec.model_copy(
        update={"edges": [e for e in spec.edges if e.edge_id != f"e_prep_{i}"]}
    )


MUTATORS = {
    "PORT_TYPE_MISMATCH": mutate_type_mismatch,
    "CYCLE": mutate_back_edge,
    "MISSING_ORGAN": mutate_missing_organ,
    "FEATURE_SCHEMA_MISMATCH": mutate_schema_mismatch,
    "UNCONNECTED_PORT": mutate_dropped_edge,
}


@st.composite
def mutated_graph_specs(draw, code: str) -> tuple[GraphSpec, int]:
    """A graph with exactly one defect of `code`; returns (spec, defective organ index)."""
    spec = draw(graph_specs())
    n_organs = sum(n.kind == "Organ_Node" for n in spec.nodes)
    i = draw(st.integers(0, n_organs - 1))
    return MUTATORS[code](spec, i), i
