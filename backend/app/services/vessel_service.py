from app.models.domain import Vessel
from app.repositories.interfaces import VesselsRepository
from app.services.errors import ResourceNotFoundError


class VesselService:
    def __init__(self, repository: VesselsRepository) -> None:
        self._repository = repository

    def list_vessels(
        self,
        port_id: str | None = None,
        search: str | None = None,
        limit: int = 100,
    ) -> list[Vessel]:
        vessels = self._repository.list_vessels()
        if port_id is not None:
            vessels = [vessel for vessel in vessels if vessel.port_id == port_id]
        if search:
            query = search.casefold()
            vessels = [
                vessel
                for vessel in vessels
                if query in vessel.name.casefold()
                or query in vessel.id.casefold()
                or query in vessel.type.casefold()
                or query in vessel.destination.casefold()
            ]
        return vessels[:limit]

    def get_vessel(self, vessel_id: str) -> Vessel:
        vessel = self._repository.get_vessel(vessel_id)
        if vessel is None:
            raise ResourceNotFoundError("Vessel", vessel_id)
        return vessel
