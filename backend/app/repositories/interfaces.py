from typing import Protocol

from app.models.domain import Port, PortStatistics, Vessel


class PortsRepository(Protocol):
    def list_ports(self) -> list[Port]: ...

    def get_port(self, port_id: str) -> Port | None: ...


class VesselsRepository(Protocol):
    def list_vessels(self) -> list[Vessel]: ...

    def get_vessel(self, vessel_id: str) -> Vessel | None: ...


class StatisticsRepository(Protocol):
    def get_statistics(self, port_id: str) -> PortStatistics | None: ...
