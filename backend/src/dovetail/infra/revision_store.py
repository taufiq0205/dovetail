"""Immutable Graph_Spec revisions stored as <data_dir>/revisions/<revision_id>.json."""
import json
import re
import threading
from pathlib import Path
from dovetail.domain.graph import GraphSpec, parse_graph_spec, print_graph_spec
_ID = re.compile(r"rev-(\d{4,})")
class RevisionStore:
    def __init__(self, data_dir: Path) -> None:
        self._dir = Path(data_dir) / "revisions"
        self._dir.mkdir(parents=True, exist_ok=True)
        self._lock = threading.Lock()
    def list_ids(self) -> list[str]:
        """Revision ids in creation order."""
        ids = [p.stem for p in self._dir.glob("rev-*.json") if _ID.fullmatch(p.stem)]
        return sorted(ids, key=lambda i: int(i[4:]))
    def add(self, spec: GraphSpec) -> str:
        """Write the spec under the next id. Never overwrites an existing revision."""
        with self._lock:
            ids = self.list_ids()
            n = int(ids[-1][4:]) + 1 if ids else 1
            revision_id = f"rev-{n:04d}"
            text = json.dumps(print_graph_spec(spec), indent=2, sort_keys=True)
            # "x" fails if the file exists, so a revision is written exactly once.
            with open(self._dir / f"{revision_id}.json", "x", encoding="utf-8") as f:
                f.write(text)
        return revision_id
    def clear(self) -> None:
        """Delete every revision; ids start again at rev-0001."""
        with self._lock:
            for i in self.list_ids():
                (self._dir / f"{i}.json").unlink()
    def get(self, revision_id: str) -> GraphSpec:
        if not _ID.fullmatch(revision_id):  # blocks path traversal
            raise KeyError(revision_id)
        try:
            text = (self._dir / f"{revision_id}.json").read_text(encoding="utf-8")
        except FileNotFoundError:
            raise KeyError(revision_id) from None
        return parse_graph_spec(json.loads(text))
