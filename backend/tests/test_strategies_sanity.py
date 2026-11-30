import pytest
from hypothesis import given

from dovetail.domain.validation import validate_graph
from fakes import FEATURE_SCHEMA, default_registry
from strategies import MUTATORS, graph_specs, mutated_graph_specs

REG = default_registry()


@given(graph_specs())
def test_valid_graphs_are_accepted(spec):
    assert validate_graph(spec, REG, FEATURE_SCHEMA).accepted


@pytest.mark.parametrize("code", MUTATORS)
def test_mutator_yields_exactly_its_error_code(code):
    @given(mutated_graph_specs(code))
    def check(case):
        spec, _ = case
        result = validate_graph(spec, REG, FEATURE_SCHEMA)
        assert [e.code for e in result.errors] == [code]

    check()
