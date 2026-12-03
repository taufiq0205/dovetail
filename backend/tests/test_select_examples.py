import pytest

from dovetail.domain.reconstruction import ExampleRow, align_proba, select_examples

ORDER = ["a", "b", "c"]


def test_align_proba_uses_record_order():
    assert align_proba([0.1, 0.7, 0.2], ["c", "a", "b"], ORDER) == [0.7, 0.2, 0.1]
    with pytest.raises(ValueError):
        align_proba([0.5, 0.5], ["a", "x"], ["a", "b"])


def test_rules_in_order_skip_picks_and_tie_by_row_index():
    rows = [
        ExampleRow(5, "a", [0.9, 0.05, 0.05], [0.8, 0.1, 0.1]),  # agree, top 0.9
        ExampleRow(2, "a", [0.9, 0.05, 0.05], [0.8, 0.1, 0.1]),  # tie with 5 -> lower index wins
        ExampleRow(7, "a", [0.4, 0.3, 0.3], [0.1, 0.8, 0.1]),    # disagree, uncertain
    ]
    ex, missing = select_examples(rows, ORDER)
    assert [(e["rule"], e["row_index"]) for e in ex] == [("confident_agreement", 2), ("uncertain", 7)]
    assert ex[1]["student_class"] == "b"
    assert missing == ["disagreement"]  # the only disagreeing row was already picked


def test_missing_rules_and_argmax_tie():
    ex, missing = select_examples([ExampleRow(1, "a", [0.5, 0.5, 0.0], [0.5, 0.5, 0.0])], ORDER)
    assert ex[0]["student_class"] == "a"
    assert missing == ["uncertain", "disagreement"]
