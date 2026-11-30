from dataclasses import dataclass
from datetime import date
from typing import Protocol


@dataclass(frozen=True)
class PositionSummary:
    observation_count: int
    vessel_count: int


@dataclass(frozen=True)
class DailyPositionActivity:
    day: date
    observation_count: int
    vessel_count: int


@dataclass(frozen=True)
class DailyPortStatistics:
    day: date
    active_vessels: int
    arrivals: int
    departures: int
    average_turnaround_hours: float


@dataclass(frozen=True)
class VesselTypeActivity:
    vessel_type: str
    vessel_count: int


class AnalyticsRepository(Protocol):
    def get_position_summary(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> PositionSummary: ...

    def get_daily_position_activity(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPositionActivity]: ...

    def get_daily_port_statistics(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPortStatistics]: ...

    def get_vessel_type_activity(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> list[VesselTypeActivity]: ...
