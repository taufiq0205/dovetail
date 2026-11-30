"""Last_Working_Revision tracking (R10.1)."""
from dovetail.domain.run import RunResult


def is_clean_run(run_result: RunResult, expected_rows: int | None = None) -> bool:
    """No failed nodes, not degraded, and exactly one prediction per row."""
    rows = [p.row_index for p in run_result.predictions]
    covered = (
        len(rows) == len(set(rows))
        and len(rows) == run_result.vital_signs.completed_predictions
        and len(rows) > 0
        and (expected_rows is None or len(rows) == expected_rows)
    )
    return covered and not run_result.degraded and not run_result.failed_node_ids


def next_last_working(
    current_id: str | None, run_result: RunResult, expected_rows: int | None = None
) -> str | None:
    """The run's revision id if the run was clean and fully covered, else `current_id`."""
    return run_result.revision_id if is_clean_run(run_result, expected_rows) else current_id
