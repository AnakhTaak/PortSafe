from app.models.domain import Port
from app.repositories.interfaces import PortsRepository
from app.services.errors import ResourceNotFoundError


class PortService:
    def __init__(self, repository: PortsRepository) -> None:
        self._repository = repository

    def list_ports(self) -> list[Port]:
        return self._repository.list_ports()

    def get_port(self, port_id: str) -> Port:
        port = self._repository.get_port(port_id)
        if port is None:
            raise ResourceNotFoundError("Port", port_id)
        return port
