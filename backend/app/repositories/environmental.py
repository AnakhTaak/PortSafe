from datetime import datetime
from typing import Protocol

from app.providers.environmental import Snapshot


class EnvironmentalDataRepository(Protocol):
    def get_snapshot(
        self,
        port_id: str,
        provider_id: str,
        dataset_code: str,
    ) -> Snapshot | None: ...

    def save_snapshot(
        self,
        port_id: str,
        provider_id: str,
        dataset_code: str,
        snapshot: Snapshot,
    ) -> None: ...

    def get_provider_status(self, provider_id: str) -> dict[str, object] | None: ...

    def save_provider_status(self, status: dict[str, object]) -> None: ...

    def list_provider_statuses(self) -> list[dict[str, object]]: ...
