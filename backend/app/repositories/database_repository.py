from sqlalchemy import func, select
from sqlalchemy.sql.selectable import Subquery

from app.core.database import SessionFactory, session_scope
from app.models.domain import Port, PortStatistics, Vessel
from app.models.orm import (
    PortRecord,
    PortStatisticRecord,
    VesselPositionRecord,
    VesselRecord,
)
from app.repositories.interfaces import (
    PortsRepository,
    StatisticsRepository,
    VesselsRepository,
)


class DatabasePortsRepository(PortsRepository):
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def list_ports(self) -> list[Port]:
        statement = select(
            PortRecord,
            func.ST_X(PortRecord.location).label("longitude"),
            func.ST_Y(PortRecord.location).label("latitude"),
        ).order_by(PortRecord.port_id)
        with session_scope(self._session_factory) as session:
            rows = session.execute(statement).all()
            return [
                Port(
                    id=record.port_id,
                    name=record.name,
                    region=record.region,
                    position=(longitude, latitude),
                    zoom=record.map_zoom,
                )
                for record, longitude, latitude in rows
            ]

    def get_port(self, port_id: str) -> Port | None:
        statement = (
            select(
                PortRecord,
                func.ST_X(PortRecord.location).label("longitude"),
                func.ST_Y(PortRecord.location).label("latitude"),
            )
            .where(PortRecord.port_id == port_id)
        )
        with session_scope(self._session_factory) as session:
            row = session.execute(statement).one_or_none()
            if row is None:
                return None
            record, longitude, latitude = row
            return Port(
                id=record.port_id,
                name=record.name,
                region=record.region,
                position=(longitude, latitude),
                zoom=record.map_zoom,
            )


class DatabaseVesselsRepository(VesselsRepository):
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    @staticmethod
    def _latest_position_statement() -> Subquery:
        return (
            select(
                VesselPositionRecord.position_id,
                VesselPositionRecord.vessel_id,
                VesselPositionRecord.port_id,
                VesselPositionRecord.is_simulated,
                VesselPositionRecord.speed_knots,
                VesselPositionRecord.heading_degrees,
                func.ST_X(VesselPositionRecord.location).label("longitude"),
                func.ST_Y(VesselPositionRecord.location).label("latitude"),
                func.row_number()
                .over(
                    partition_by=VesselPositionRecord.vessel_id,
                    order_by=(
                        VesselPositionRecord.recorded_at.desc(),
                        VesselPositionRecord.position_id.desc(),
                    ),
                )
                .label("position_rank"),
            )
            .subquery()
        )

    def _get_vessels(self, vessel_id: str | None = None) -> list[Vessel]:
        latest_position = self._latest_position_statement()
        statement = (
            select(
                VesselRecord,
                latest_position.c.port_id,
                latest_position.c.speed_knots,
                latest_position.c.heading_degrees,
                latest_position.c.longitude,
                latest_position.c.latitude,
            )
            .join(
                latest_position,
                latest_position.c.vessel_id == VesselRecord.vessel_id,
            )
            .where(latest_position.c.position_rank == 1)
            .where(VesselRecord.is_simulated.is_(True))
            .where(latest_position.c.is_simulated.is_(True))
            .order_by(VesselRecord.vessel_id)
        )
        if vessel_id is not None:
            statement = statement.where(VesselRecord.vessel_id == vessel_id)

        with session_scope(self._session_factory) as session:
            rows = session.execute(statement).all()
            return [
                Vessel(
                    id=record.vessel_id,
                    name=record.name,
                    type=record.vessel_type,
                    position=(longitude, latitude),
                    heading=heading_degrees,
                    speed_knots=speed_knots,
                    destination=record.destination,
                    estimated_arrival=record.estimated_arrival,
                    status=record.navigation_status,
                    port_id=port_id,
                )
                for (
                    record,
                    port_id,
                    speed_knots,
                    heading_degrees,
                    longitude,
                    latitude,
                ) in rows
            ]

    def list_vessels(self) -> list[Vessel]:
        return self._get_vessels()

    def get_vessel(self, vessel_id: str) -> Vessel | None:
        vessels = self._get_vessels(vessel_id)
        return vessels[0] if vessels else None


class DatabaseStatisticsRepository(StatisticsRepository):
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def get_statistics(self, port_id: str) -> PortStatistics | None:
        statement = (
            select(PortStatisticRecord)
            .where(PortStatisticRecord.port_id == port_id)
            .where(PortStatisticRecord.is_simulated.is_(True))
            .order_by(
                PortStatisticRecord.recorded_at.desc(),
                PortStatisticRecord.statistic_id.desc(),
            )
            .limit(1)
        )
        with session_scope(self._session_factory) as session:
            record = session.scalar(statement)
            if record is None:
                return None
            return PortStatistics(
                port_id=record.port_id,
                active_vessels=record.active_vessels,
                arrivals_today=record.arrivals,
                departures_today=record.departures,
                average_turnaround_hours=float(record.average_turnaround_hours),
            )
