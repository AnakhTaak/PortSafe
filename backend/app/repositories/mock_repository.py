from app.data.mock_data import PORTS, STATISTICS, VESSELS
from app.models.domain import Port, PortStatistics, Vessel
from app.repositories.interfaces import (
    PortsRepository,
    StatisticsRepository,
    VesselsRepository,
)


class MockPortsRepository(PortsRepository):
    def list_ports(self) -> list[Port]:
        return list(PORTS)

    def get_port(self, port_id: str) -> Port | None:
        return next((port for port in PORTS if port.id == port_id), None)


class MockVesselsRepository(VesselsRepository):
    def list_vessels(self) -> list[Vessel]:
        return list(VESSELS)

    def get_vessel(self, vessel_id: str) -> Vessel | None:
        return next((vessel for vessel in VESSELS if vessel.id == vessel_id), None)


class MockStatisticsRepository(StatisticsRepository):
    def get_statistics(self, port_id: str) -> PortStatistics | None:
        return STATISTICS.get(port_id)
