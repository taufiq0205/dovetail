"""SQLite organ table and joblib artifact files for the Model_Registry."""

import json
import shutil
import sqlite3
from pathlib import Path

import joblib

from dovetail.domain.organs import OrganMetadata

_SCHEMA = """
CREATE TABLE IF NOT EXISTS organs (
    organ_id TEXT NOT NULL,
    version INTEGER NOT NULL,
    model_family TEXT NOT NULL,
    feature_schema_json TEXT NOT NULL,
    class_ordering_json TEXT NOT NULL,
    artifact_location TEXT NOT NULL,
    availability TEXT NOT NULL CHECK (availability IN ('available', 'unavailable')),
    PRIMARY KEY (organ_id, version)
)
"""
_COLUMNS = (
    "organ_id, version, model_family, feature_schema_json, "
    "class_ordering_json, artifact_location, availability"
)


def _to_meta(row: tuple) -> OrganMetadata:
    return OrganMetadata(
        organ_id=row[0],
        version=row[1],
        model_family=row[2],
        feature_schema=json.loads(row[3]),
        class_ordering=json.loads(row[4]),
        artifact_location=row[5],
        availability=row[6],
    )


class RegistryStore:
    def __init__(self, data_dir: Path) -> None:
        self.data_dir = Path(data_dir)
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self._db = self.data_dir / "registry.sqlite"
        with self._connect() as con:
            con.execute(_SCHEMA)

    def _connect(self) -> sqlite3.Connection:
        # One connection per call keeps the store safe across worker threads.
        return sqlite3.connect(self._db, timeout=30)

    @staticmethod
    def artifact_relpath(organ_id: str, version: int) -> str:
        return f"artifacts/{organ_id}/{version}/model.joblib"

    def next_version(self, organ_id: str) -> int:
        with self._connect() as con:
            row = con.execute(
                "SELECT MAX(version) FROM organs WHERE organ_id = ?", (organ_id,)
            ).fetchone()
        return (row[0] or 0) + 1

    def insert(self, estimator: object, meta: OrganMetadata) -> OrganMetadata:
        """Assign the next version, write the artifact, and insert the row atomically."""
        con = self._connect()
        try:
            con.execute("BEGIN IMMEDIATE")
            row = con.execute(
                "SELECT MAX(version) FROM organs WHERE organ_id = ?", (meta.organ_id,)
            ).fetchone()
            version = (row[0] or 0) + 1
            location = self.artifact_relpath(meta.organ_id, version)
            path = self.data_dir / location
            path.parent.mkdir(parents=True, exist_ok=True)
            joblib.dump(estimator, path)
            stored = meta.model_copy(
                update={"version": version, "artifact_location": location}
            )
            con.execute(
                f"INSERT INTO organs ({_COLUMNS}) VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    stored.organ_id,
                    stored.version,
                    stored.model_family,
                    json.dumps(stored.feature_schema),
                    json.dumps(stored.class_ordering),
                    stored.artifact_location,
                    stored.availability,
                ),
            )
            con.commit()
            return stored
        except BaseException:
            con.rollback()
            raise
        finally:
            con.close()

    def get(self, organ_id: str, version: int) -> OrganMetadata:
        with self._connect() as con:
            row = con.execute(
                f"SELECT {_COLUMNS} FROM organs WHERE organ_id = ? AND version = ?",
                (organ_id, version),
            ).fetchone()
        if row is None:
            raise KeyError((organ_id, version))
        return _to_meta(row)

    def list_all(self) -> list[OrganMetadata]:
        with self._connect() as con:
            rows = con.execute(
                f"SELECT {_COLUMNS} FROM organs ORDER BY organ_id, version"
            ).fetchall()
        return [_to_meta(r) for r in rows]

    def set_availability(self, organ_id: str, version: int, status: str) -> None:
        with self._connect() as con:
            cur = con.execute(
                "UPDATE organs SET availability = ? WHERE organ_id = ? AND version = ?",
                (status, organ_id, version),
            )
        if cur.rowcount == 0:
            raise KeyError((organ_id, version))

    def clear(self) -> None:
        """Forget every organ and delete its artifacts, quarantined ones included."""
        with self._connect() as con:
            con.execute("DELETE FROM organs")
        for name in ("artifacts", "quarantine"):
            shutil.rmtree(self.data_dir / name, ignore_errors=True)

    def load_artifact(self, meta: OrganMetadata) -> object:
        return joblib.load(self.data_dir / meta.artifact_location)

    def artifact_exists(self, meta: OrganMetadata) -> bool:
        return (self.data_dir / meta.artifact_location).is_file()
