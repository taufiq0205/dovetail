"""Model_Registry: versioned organ metadata plus joblib artifacts (R2.2, R2.3, R8.3)."""

from pathlib import Path

from dovetail.domain.organs import ArtifactUnavailableError, OrganMetadata
from dovetail.infra.registry_store import RegistryStore


class RegistrySnapshot:
    """Read-only metadata view for the validator; sees organs registered before it was taken."""

    def __init__(self, organs: list[OrganMetadata]) -> None:
        self._by_key = {(o.organ_id, o.version): o for o in organs}

    def lookup(self, organ_id: str, version: int) -> OrganMetadata | None:
        return self._by_key.get((organ_id, version))


class ModelRegistry:
    def __init__(self, data_dir: Path) -> None:
        self._store = RegistryStore(data_dir)

    def next_version(self, organ_id: str) -> int:
        return self._store.next_version(organ_id)

    def register(self, estimator: object, meta: OrganMetadata) -> OrganMetadata:
        """Store the estimator under the next version; the caller's version and location are ignored."""
        return self._store.insert(estimator, meta)

    def get_meta(self, organ_id: str, version: int) -> OrganMetadata:
        return self._store.get(organ_id, version)

    def list_organs(self) -> list[OrganMetadata]:
        return self._store.list_all()

    def set_availability(self, organ_id: str, version: int, status: str) -> None:
        self._store.set_availability(organ_id, version, status)

    def load_estimator(self, organ_id: str, version: int) -> object:
        meta = self._store.get(organ_id, version)
        if meta.availability == "unavailable" or not self._store.artifact_exists(meta):
            raise ArtifactUnavailableError(organ_id, version)
        return self._store.load_artifact(meta)

    def clear(self) -> None:
        self._store.clear()

    def snapshot(self) -> RegistrySnapshot:
        return RegistrySnapshot(self.list_organs())
