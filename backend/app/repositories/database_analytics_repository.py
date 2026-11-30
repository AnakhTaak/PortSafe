from datetime import date, datetime, time, timedelta, timezone

from sqlalchemy import Date, cast, distinct, func, select
from sqlalchemy.sql.elements import ColumnElement

from app.core.database import SessionFactory, session_scope
from app.models.orm import PortStatisticRecord, VesselPositionRecord, VesselRecord
from app.repositories.analytics import (
    DailyPortStatistics,
    DailyPositionActivity,
    PositionSummary,
    VesselTypeActivity,
)


def _utc_bounds(
    start_date: date,
    end_date: date,
) -> tuple[datetime, datetime]:
    start = datetime.combine(start_date, time.min, tzinfo=timezone.utc)
    end_exclusive = datetime.combine(
        end_date + timedelta(days=1),
        time.min,
        tzinfo=timezone.utc,
    )
    return start, end_exclusive


def _utc_day_expression(column: ColumnElement[datetime]) -> ColumnElement[date]:
    return cast(func.date_trunc("day", func.timezone("UTC", column)), Date)


class DatabaseAnalyticsRepository:
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    @staticmethod
    def _position_filters(
        port_id: str,
        start: datetime,
        end_exclusive: datetime,
    ) -> tuple[object, ...]:
        return (
            VesselPositionRecord.port_id == port_id,
            VesselPositionRecord.is_simulated.is_(True),
            VesselPositionRecord.recorded_at >= start,
            VesselPositionRecord.recorded_at < end_exclusive,
        )

    @staticmethod
    def _statistics_filters(
        port_id: str,
        start: datetime,
        end_exclusive: datetime,
    ) -> tuple[object, ...]:
        return (
            PortStatisticRecord.port_id == port_id,
            PortStatisticRecord.is_simulated.is_(True),
            PortStatisticRecord.recorded_at >= start,
            PortStatisticRecord.recorded_at < end_exclusive,
        )

    def get_position_summary(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> PositionSummary:
        start, end_exclusive = _utc_bounds(start_date, end_date)
        statement = select(
            func.count(VesselPositionRecord.position_id),
            func.count(distinct(VesselPositionRecord.vessel_id)),
        ).where(*self._position_filters(port_id, start, end_exclusive))
        with session_scope(self._session_factory) as session:
            observation_count, vessel_count = session.execute(statement).one()
        return PositionSummary(
            observation_count=observation_count,
            vessel_count=vessel_count,
        )

    def get_daily_position_activity(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPositionActivity]:
        start, end_exclusive = _utc_bounds(start_date, end_date)
        day = _utc_day_expression(VesselPositionRecord.recorded_at)
        statement = (
            select(
                day.label("day"),
                func.count(VesselPositionRecord.position_id).label(
                    "observation_count"
                ),
                func.count(distinct(VesselPositionRecord.vessel_id)).label(
                    "vessel_count"
                ),
            )
            .where(*self._position_filters(port_id, start, end_exclusive))
            .group_by(day)
            .order_by(day)
        )
        with session_scope(self._session_factory) as session:
            rows = session.execute(statement).all()
        return [
            DailyPositionActivity(
                day=day_value,
                observation_count=observation_count,
                vessel_count=vessel_count,
            )
            for day_value, observation_count, vessel_count in rows
        ]

    def get_daily_port_statistics(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPortStatistics]:
        start, end_exclusive = _utc_bounds(start_date, end_date)
        day = _utc_day_expression(PortStatisticRecord.recorded_at)
        ranked = (
            select(
                day.label("day"),
                PortStatisticRecord.active_vessels.label("active_vessels"),
                PortStatisticRecord.arrivals.label("arrivals"),
                PortStatisticRecord.departures.label("departures"),
                PortStatisticRecord.average_turnaround_hours.label(
                    "average_turnaround_hours"
                ),
                func.row_number()
                .over(
                    partition_by=day,
                    order_by=(
                        PortStatisticRecord.recorded_at.desc(),
                        PortStatisticRecord.statistic_id.desc(),
                    ),
                )
                .label("daily_rank"),
            )
            .where(*self._statistics_filters(port_id, start, end_exclusive))
            .subquery()
        )
        statement = (
            select(
                ranked.c.day,
                ranked.c.active_vessels,
                ranked.c.arrivals,
                ranked.c.departures,
                ranked.c.average_turnaround_hours,
            )
            .where(ranked.c.daily_rank == 1)
            .order_by(ranked.c.day)
        )
        with session_scope(self._session_factory) as session:
            rows = session.execute(statement).all()
        return [
            DailyPortStatistics(
                day=day_value,
                active_vessels=active_vessels,
                arrivals=arrivals,
                departures=departures,
                average_turnaround_hours=float(turnaround_hours),
            )
            for (
                day_value,
                active_vessels,
                arrivals,
                departures,
                turnaround_hours,
            ) in rows
        ]

    def get_vessel_type_activity(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> list[VesselTypeActivity]:
        start, end_exclusive = _utc_bounds(start_date, end_date)
        statement = (
            select(
                VesselRecord.vessel_type,
                func.count(distinct(VesselPositionRecord.vessel_id)),
            )
            .join(
                VesselPositionRecord,
                VesselPositionRecord.vessel_id == VesselRecord.vessel_id,
            )
            .where(
                *self._position_filters(port_id, start, end_exclusive),
                VesselRecord.is_simulated.is_(True),
            )
            .group_by(VesselRecord.vessel_type)
            .order_by(VesselRecord.vessel_type)
        )
        with session_scope(self._session_factory) as session:
            rows = session.execute(statement).all()
        return [
            VesselTypeActivity(vessel_type, vessel_count)
            for vessel_type, vessel_count in rows
        ]
