from app.models.domain import PortStatistics
from app.repositories.interfaces import StatisticsRepository
from app.services.errors import ResourceNotFoundError


class StatisticsService:
    def __init__(self, repository: StatisticsRepository) -> None:
        self._repository = repository

    def get_statistics(self, port_id: str) -> PortStatistics:
        statistics = self._repository.get_statistics(port_id)
        if statistics is None:
            raise ResourceNotFoundError("Statistics", port_id)
        return statistics
