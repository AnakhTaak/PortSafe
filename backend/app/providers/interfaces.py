from typing import Protocol

from app.models.domain import ObservationFrame, Vessel, VesselObservation


class VesselDataProvider(Protocol):
    def current_vessels(self, port_id: str | None = None) -> list[Vessel]: ...

    def history_frames(self, port_id: str, limit: int) -> list[ObservationFrame]: ...


class SimulationScenarioProvider(Protocol):
    def initial_vessels(self) -> list[Vessel]: ...

    def route_for(self, vessel_id: str) -> tuple[tuple[float, float], ...]: ...


class ObservationSink(Protocol):
    def insert_many(self, observations: list[VesselObservation]) -> int: ...
