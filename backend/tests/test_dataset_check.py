"""check_dataset: one test per rule, on small synthetic frames."""
import numpy as np
import pandas as pd
import pytest

from dovetail.domain.dataset_check import MAX_FEATURES, MAX_ROWS, MIN_ROWS, check_dataset


def make_df(rows: int = 300, classes: int = 3, features: int = 4) -> pd.DataFrame:
    rng = np.random.default_rng(0)
    df = pd.DataFrame(rng.normal(size=(rows, features)), columns=[f"f{i}" for i in range(features)])
    df["label"] = [f"c{i % classes}" for i in range(rows)]
    return df


def codes(issues) -> list[str]:
    return [i.code for i in issues]


def test_valid_file_reports_facts():
    r = check_dataset(make_df(), "label")
    assert r.ok and r.errors == []
    assert (r.rows, r.feature_count) == (300, 4)
    assert r.classes == ["c0", "c1", "c2"] and r.class_counts == {"c0": 100, "c1": 100, "c2": 100}
    assert r.feature_columns == ["f0", "f1", "f2", "f3"]


def test_text_column_is_named_and_can_be_left_out():
    df = make_df().assign(color="red")
    r = check_dataset(df, "label")
    assert codes(r.errors) == ["feature_not_numeric"]
    assert "`color` has text; convert it to numbers or leave it out" in r.errors[0].message
    assert check_dataset(df, "label", ["f0", "f1"]).ok


def test_empty_cells_in_feature():
    df = make_df()
    df.loc[3, "f1"] = np.nan
    r = check_dataset(df, "label")
    assert codes(r.errors) == ["feature_empty_cells"] and "`f1`" in r.errors[0].message


def test_infinite_value_in_feature():
    df = make_df()
    df.loc[3, "f1"] = np.inf
    assert codes(check_dataset(df, "label").errors) == ["feature_not_finite"]


def test_missing_label_column():
    assert codes(check_dataset(make_df(), "nope").errors) == ["label_missing"]


def test_empty_label_cells():
    df = make_df()
    df.loc[0, "label"] = None
    assert "label_empty_cells" in codes(check_dataset(df, "label").errors)


def test_unknown_feature_and_label_as_feature():
    r = check_dataset(make_df(), "label", ["f0", "ghost", "label"])
    assert sorted(codes(r.errors)) == ["feature_missing", "label_in_features"]


def test_single_class():
    assert "too_few_classes" in codes(check_dataset(make_df(classes=1), "label").errors)


@pytest.mark.parametrize("rows,code", [(MIN_ROWS - 1, "too_few_rows"), (MAX_ROWS + 1, "too_many_rows")])
def test_row_limits(rows, code):
    assert code in codes(check_dataset(make_df(rows=rows, features=2), "label").errors)


def test_smallest_verified_size_passes():
    assert check_dataset(make_df(rows=MIN_ROWS), "label").ok


def test_too_many_features():
    r = check_dataset(make_df(features=MAX_FEATURES + 1), "label")
    assert "too_many_features" in codes(r.errors) and "CPU-friendly" in r.errors[0].message


def test_history_split_smaller_than_required():
    r = check_dataset(make_df(), "label", min_history_records=1000)
    assert codes(r.errors) == ["history_too_small"]


def test_class_with_one_row_breaks_the_split():
    df = make_df()
    df.loc[0, "label"] = "rare"  # one row can land in only one split, so train or test misses it
    r = check_dataset(df, "label")
    assert not r.ok and "class_missing_from_split" in codes(r.errors)
    assert "small_class" in codes(r.warnings)


def test_small_class_that_still_splits_is_only_a_warning():
    df = make_df(rows=1000)
    df.loc[:7, "label"] = "few"  # 8 rows: warned, and (seed 42) present in train and test
    r = check_dataset(df, "label")
    assert r.ok and "small_class" in codes(r.warnings)
