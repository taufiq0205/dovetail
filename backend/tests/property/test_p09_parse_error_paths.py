# Feature: dovetail-mvp, Property 9: Parse errors report JSON paths
"""Validates: Requirements 3.2"""
import copy

import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from dovetail.domain.graph import GraphSpecError, parse_graph_spec

from test_p08_graph_roundtrip import graph_doc

ENUM_KEYS = {"kind", "port_type"}


def _walk(value, path=()):
    """Yield (path tuple, value) for every node of the document."""
    yield path, value
    if isinstance(value, dict):
        for k, v in value.items():
            yield from _walk(v, (*path, k))
    elif isinstance(value, list):
        for i, v in enumerate(value):
            yield from _walk(v, (*path, i))


def _fmt(path):
    return "$" + "".join(f"[{p}]" if isinstance(p, int) else f".{p}" for p in path)


def _set(doc, path, value):
    target = doc
    for p in path[:-1]:
        target = target[p]
    target[path[-1]] = value


@st.composite
def violated(draw):
    """A valid doc with one injected violation, plus the path that must be reported."""
    doc = copy.deepcopy(draw(graph_doc))
    sites = list(_walk(doc))
    kind = draw(st.sampled_from(["wrong_type", "unknown_key", "bad_enum"]))
    if kind == "unknown_key":
        path = draw(st.sampled_from([p for p, v in sites if isinstance(v, dict)]))
        key = draw(st.text("xyz", min_size=1, max_size=5).map(lambda s: "extra_" + s))
        target = doc
        for p in path:
            target = target[p]
        target[key] = 1
        return doc, _fmt((*path, key))
    if kind == "bad_enum":
        candidates = [p for p, v in sites if p and p[-1] in ENUM_KEYS and isinstance(v, str)]
        if not candidates:  # no enum field in this doc: fall back to the unknown-key case
            doc["extra_root"] = 1
            return doc, "$.extra_root"
        path = draw(st.sampled_from(candidates))
        _set(doc, path, "NOT_AN_ENUM_VALUE")
        return doc, _fmt(path)
    # wrong type: a list is never a valid str, int, or enum value
    candidates = [p for p, v in sites if p and isinstance(v, (str, int)) and not isinstance(v, bool)]
    if not candidates:
        doc["nodes"] = "not-a-list"
        return doc, "$.nodes"
    path = draw(st.sampled_from(candidates))
    _set(doc, path, [])
    return doc, _fmt(path)


@settings(max_examples=200, deadline=None)
@given(violated())
def test_injected_violation_path_is_reported(case):
    doc, expected = case
    with pytest.raises(GraphSpecError) as exc_info:
        parse_graph_spec(doc)
    assert expected in {v.path for v in exc_info.value.violations}
