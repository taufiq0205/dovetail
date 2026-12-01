"""SQLite Inference_History store at <data_dir>/history.sqlite (R7)."""
import sqlite3
from collections.abc import Iterable
from pathlib import Path

from dovetail.domain.history import HistoryRecord, decode, encode

_SCHEMA = """
CREATE TABLE IF NOT EXISTS inference_history (
  id            INTEGER PRIMARY KEY AUTOINCREMENT,
  run_id        TEXT NOT NULL,
  revision_id   TEXT NOT NULL,
  node_id       TEXT NOT NULL,
  organ_id      TEXT NOT NULL,
  organ_version INTEGER NOT NULL,
  row_index     INTEGER NOT NULL,
  input_json    TEXT NOT NULL,
  predicted_class TEXT NOT NULL,
  proba_json    TEXT,
  class_ordering_json TEXT
);
CREATE INDEX IF NOT EXISTS idx_hist_organ ON inference_history(organ_id, organ_version);
CREATE INDEX IF NOT EXISTS idx_hist_run   ON inference_history(run_id);
"""
_COLS = (
    "run_id, revision_id, node_id, organ_id, organ_version, row_index, "
    "input_json, predicted_class, proba_json, class_ordering_json"
)


def _opt(value) -> str | None:
    return None if value is None else encode(value)


def _to_record(r: tuple) -> HistoryRecord:
    return HistoryRecord(
        run_id=r[0], revision_id=r[1], node_id=r[2], organ_id=r[3],
        organ_version=r[4], row_index=r[5], inputs=decode(r[6]),
        predicted_class=r[7],
        proba=None if r[8] is None else decode(r[8]),
        class_ordering=None if r[9] is None else decode(r[9]),
    )


class HistoryStore:
    def __init__(self, path: Path | str):
        """`path` is a file path or ':memory:'."""
        if str(path) != ":memory:":
            Path(path).parent.mkdir(parents=True, exist_ok=True)
        # Runs execute on worker threads; the API serializes them with a run lock.
        self._db = sqlite3.connect(str(path), check_same_thread=False)
        self._db.executescript(_SCHEMA)

    def append_many(self, records: Iterable[HistoryRecord]) -> None:
        rows = [
            (r.run_id, r.revision_id, r.node_id, r.organ_id, r.organ_version,
             r.row_index, encode(r.inputs), r.predicted_class,
             _opt(r.proba), _opt(r.class_ordering))
            for r in records
        ]
        with self._db:  # single transaction; rolls back on error
            self._db.executemany(
                f"INSERT INTO inference_history ({_COLS}) VALUES (?,?,?,?,?,?,?,?,?,?)",
                rows,
            )

    def read_for_organ(self, organ_id: str, version: int) -> list[HistoryRecord]:
        cur = self._db.execute(
            f"SELECT {_COLS} FROM inference_history "
            "WHERE organ_id=? AND organ_version=? ORDER BY id",
            (organ_id, version),
        )
        return [_to_record(r) for r in cur]

    def read_for_run(self, run_id: str) -> list[HistoryRecord]:
        cur = self._db.execute(
            f"SELECT {_COLS} FROM inference_history WHERE run_id=? ORDER BY id",
            (run_id,),
        )
        return [_to_record(r) for r in cur]

    def clear(self) -> None:
        """Delete every record (Demo_Sequence reset, R19.4)."""
        with self._db:
            self._db.execute("DELETE FROM inference_history")

    def close(self) -> None:
        self._db.close()
