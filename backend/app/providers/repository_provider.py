from collections import defaultdict
from datetime import datetime

from app.models.domain import ObservationFrame, Vessel
from app.providers.interfaces import VesselDataProvider
from app.repositories.interfaces import (
    VesselObservationRepository,
    VesselsRepository,
)


class RepositoryVesselDataProvider(VesselDataProvider):
    def __init__(
        self,
        vessels_repository: VesselsRepository,
        observation_repository: VesselObservationRepository,
    ) -> None:
        self._vessels_repository = vessels_repository
        self._observation_repository = observation_repository

    def current_vessels(self, port_id: str | None = None) -> list[Vessel]:
        vessels = self._vessels_repository.list_vessels()
        if port_id is not None:
            vessels = [vessel for vessel in vessels if vessel.port_id == port_id]
        return vessels

    def history_frames(
        self,
        port_id: str,
        limit: int,
    ) -> list[ObservationFrame]:
        grouped: dict[datetime, list[Vessel]] = defaultdict(list)
        for observation in self._observation_repository.list_observations(
            port_id,
            limit,
        ):
            grouped[observation.recorded_at].append(observation.vessel)
        return [
            ObservationFrame(recorded_at=recorded_at, vessels=vessels)
            for recorded_at, vessels in sorted(grouped.items())
        ]


class RecordedDemoProvider(VesselDataProvider):
    def __init__(self, vessels: list[Vessel]) -> None:
        self._vessels = vessels

    def current_vessels(self, port_id: str | None = None) -> list[Vessel]:
        if port_id is None:
            return list(self._vessels)
        return [vessel for vessel in self._vessels if vessel.port_id == port_id]

    def history_frames(
        self,
        _port_id: str,
        _limit: int,
    ) -> list[ObservationFrame]:
        return []
