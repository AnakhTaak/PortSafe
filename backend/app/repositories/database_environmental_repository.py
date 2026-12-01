from uuid import NAMESPACE_URL, uuid5

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert

from app.core.database import SessionFactory, session_scope
from app.models.orm import (
    ExternalDataSnapshotRecord,
    ExternalProviderStatusRecord,
)
from app.providers.environmental import Snapshot


class DatabaseEnvironmentalDataRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def get_snapshot(
        self,
        port_id: str,
        provider_id: str,
        dataset_code: str,
    ) -> Snapshot | None:
        statement = select(ExternalDataSnapshotRecord).where(
            ExternalDataSnapshotRecord.port_id == port_id,
            ExternalDataSnapshotRecord.provider_id == provider_id,
            ExternalDataSnapshotRecord.dataset_code == dataset_code,
        )
        with session_scope(self._session_factory) as session:
            record = session.execute(statement).scalar_one_or_none()
        if record is None:
            return None
        return Snapshot(
            payload=record.payload,
            retrieved_at=record.retrieved_at,
            observed_at=record.observed_at,
        )

    def save_snapshot(
        self,
        port_id: str,
        provider_id: str,
        dataset_code: str,
        snapshot: Snapshot,
    ) -> None:
        values = {
            "snapshot_id": uuid5(
                NAMESPACE_URL,
                f"portsafe:official:{port_id}:{provider_id}:{dataset_code}",
            ),
            "port_id": port_id,
            "provider_id": provider_id,
            "dataset_code": dataset_code,
            "retrieved_at": snapshot.retrieved_at,
            "observed_at": snapshot.observed_at,
            "payload": snapshot.payload,
            "is_simulated": False,
        }
        statement = insert(ExternalDataSnapshotRecord).values(**values)
        statement = statement.on_conflict_do_update(
            constraint="uq_external_snapshot_port_provider_dataset",
            set_={
                "retrieved_at": statement.excluded.retrieved_at,
                "observed_at": statement.excluded.observed_at,
                "payload": statement.excluded.payload,
                "is_simulated": False,
            },
        )
        with session_scope(self._session_factory) as session:
            session.execute(statement)

    def get_provider_status(self, provider_id: str) -> dict[str, object] | None:
        statement = select(ExternalProviderStatusRecord).where(
            ExternalProviderStatusRecord.provider_id == provider_id
        )
        with session_scope(self._session_factory) as session:
            record = session.execute(statement).scalar_one_or_none()
        return self._status_dict(record) if record is not None else None

    def save_provider_status(self, status: dict[str, object]) -> None:
        statement = insert(ExternalProviderStatusRecord).values(**status)
        statement = statement.on_conflict_do_update(
            index_elements=[ExternalProviderStatusRecord.provider_id],
            set_={
                "name": statement.excluded.name,
                "status": statement.excluded.status,
                "last_checked_at": statement.excluded.last_checked_at,
                "last_success_at": statement.excluded.last_success_at,
                "data_updated_at": statement.excluded.data_updated_at,
                "message": statement.excluded.message,
                "attribution": statement.excluded.attribution,
                "source_url": statement.excluded.source_url,
                "is_simulated": False,
            },
        )
        with session_scope(self._session_factory) as session:
            session.execute(statement)

    def list_provider_statuses(self) -> list[dict[str, object]]:
        statement = select(ExternalProviderStatusRecord).order_by(
            ExternalProviderStatusRecord.provider_id
        )
        with session_scope(self._session_factory) as session:
            records = session.execute(statement).scalars().all()
        return [self._status_dict(record) for record in records]

    @staticmethod
    def _status_dict(record: ExternalProviderStatusRecord) -> dict[str, object]:
        return {
            "provider_id": record.provider_id,
            "name": record.name,
            "status": record.status,
            "last_checked_at": record.last_checked_at,
            "last_success_at": record.last_success_at,
            "data_updated_at": record.data_updated_at,
            "message": record.message,
            "attribution": record.attribution,
            "source_url": record.source_url,
            "simulated": False,
        }
