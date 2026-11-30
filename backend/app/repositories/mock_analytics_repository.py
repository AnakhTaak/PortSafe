from datetime import date, datetime, timezone

from app.models.domain import PortStatistics, Vessel
from app.repositories.analytics import (
    DailyPortStatistics,
    DailyPositionActivity,
    PositionSummary,
    VesselTypeActivity,
)
from app.repositories.interfaces import StatisticsRepository, VesselsRepository


class MockAnalyticsRepository:
    """Derive a single current-day snapshot from the existing mock repositories."""

    def __init__(
        self,
        vessels_repository: VesselsRepository,
        statistics_repository: StatisticsRepository,
    ) -> None:
        self._vessels_repository = vessels_repository
        self._statistics_repository = statistics_repository

    @staticmethod
    def _includes_today(start_date: date, end_date: date) -> bool:
        today = datetime.now(timezone.utc).date()
        return start_date <= today <= end_date

    def _vessels_for_period(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> list[Vessel]:
        if not self._includes_today(start_date, end_date):
            return []
        return [
            vessel
            for vessel in self._vessels_repository.list_vessels()
            if vessel.port_id == port_id
        ]

    def get_position_summary(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> PositionSummary:
        vessels = self._vessels_for_period(port_id, start_date, end_date)
        return PositionSummary(
            observation_count=len(vessels),
            vessel_count=len({vessel.id for vessel in vessels}),
        )

    def get_daily_position_activity(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPositionActivity]:
        today = datetime.now(timezone.utc).date()
        vessels = self._vessels_for_period(port_id, start_date, end_date)
        if not vessels:
            return []
        return [
            DailyPositionActivity(
                day=today,
                observation_count=len(vessels),
                vessel_count=len({vessel.id for vessel in vessels}),
            )
        ]

    def get_daily_port_statistics(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPortStatistics]:
        today = datetime.now(timezone.utc).date()
        if not self._includes_today(start_date, end_date):
            return []
        statistics: PortStatistics | None = self._statistics_repository.get_statistics(
            port_id
        )
        if statistics is None:
            return []
        return [
            DailyPortStatistics(
                day=today,
                active_vessels=statistics.active_vessels,
                arrivals=statistics.arrivals_today,
                departures=statistics.departures_today,
                average_turnaround_hours=statistics.average_turnaround_hours,
            )
        ]

    def get_vessel_type_activity(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> list[VesselTypeActivity]:
        counts: dict[str, int] = {}
        for vessel in self._vessels_for_period(port_id, start_date, end_date):
            counts[vessel.type] = counts.get(vessel.type, 0) + 1
        return [
            VesselTypeActivity(vessel_type, counts[vessel_type])
            for vessel_type in sorted(counts)
        ]
