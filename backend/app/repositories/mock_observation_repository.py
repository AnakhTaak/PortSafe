from collections.abc import Sequence
from threading import RLock

from app.models.domain import VesselObservation
from app.repositories.interfaces import VesselObservationRepository


class MockVesselObservationRepository(VesselObservationRepository):
    def __init__(self) -> None:
        self._observations: dict[str, VesselObservation] = {}
        self._lock = RLock()

    def insert_many(self, observations: Sequence[VesselObservation]) -> int:
        with self._lock:
            added = 0
            for observation in observations:
                key = str(observation.position_id)
                if key not in self._observations:
                    self._observations[key] = observation
                    added += 1
            return added

    def list_observations(
        self,
        port_id: str,
        limit: int,
    ) -> list[VesselObservation]:
        with self._lock:
            matching = [
                observation
                for observation in self._observations.values()
                if observation.vessel.port_id == port_id
            ]
        return sorted(
            matching,
            key=lambda observation: (observation.recorded_at, observation.position_id),
        )[-limit:]
