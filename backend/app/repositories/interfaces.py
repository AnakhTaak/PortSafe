from typing import Protocol, Sequence

from app.models.domain import Port, PortStatistics, Vessel, VesselObservation


class PortsRepository(Protocol):
    def list_ports(self) -> list[Port]: ...

    def get_port(self, port_id: str) -> Port | None: ...


class VesselsRepository(Protocol):
    def list_vessels(self) -> list[Vessel]: ...

    def get_vessel(self, vessel_id: str) -> Vessel | None: ...


class StatisticsRepository(Protocol):
    def get_statistics(self, port_id: str) -> PortStatistics | None: ...


class VesselObservationRepository(Protocol):
    def insert_many(self, observations: Sequence[VesselObservation]) -> int: ...

    def list_observations(
        self,
        port_id: str,
        limit: int,
    ) -> list[VesselObservation]: ...
