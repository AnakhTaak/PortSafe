from threading import RLock

from app.providers.environmental import Snapshot


class MockEnvironmentalDataRepository:
    def __init__(self) -> None:
        self._snapshots: dict[tuple[str, str, str], Snapshot] = {}
        self._statuses: dict[str, dict[str, object]] = {}
        self._lock = RLock()

    def get_snapshot(
        self,
        port_id: str,
        provider_id: str,
        dataset_code: str,
    ) -> Snapshot | None:
        with self._lock:
            return self._snapshots.get((port_id, provider_id, dataset_code))

    def save_snapshot(
        self,
        port_id: str,
        provider_id: str,
        dataset_code: str,
        snapshot: Snapshot,
    ) -> None:
        with self._lock:
            self._snapshots[(port_id, provider_id, dataset_code)] = snapshot

    def get_provider_status(self, provider_id: str) -> dict[str, object] | None:
        with self._lock:
            status = self._statuses.get(provider_id)
            return dict(status) if status else None

    def save_provider_status(self, status: dict[str, object]) -> None:
        with self._lock:
            self._statuses[str(status["provider_id"])] = dict(status)

    def list_provider_statuses(self) -> list[dict[str, object]]:
        with self._lock:
            return [
                dict(self._statuses[key])
                for key in sorted(self._statuses)
            ]
