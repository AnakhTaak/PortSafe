from collections.abc import Sequence

from geoalchemy2.elements import WKTElement
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert

from app.core.database import SessionFactory, session_scope
from app.models.domain import Vessel, VesselObservation
from app.models.orm import VesselPositionRecord, VesselRecord
from app.repositories.interfaces import VesselObservationRepository


class DatabaseVesselObservationRepository(VesselObservationRepository):
    def __init__(self, session_factory: SessionFactory) -> None:
        self._session_factory = session_factory

    def insert_many(self, observations: Sequence[VesselObservation]) -> int:
        if not observations:
            return 0
        values = [
            {
                "position_id": observation.position_id,
                "vessel_id": observation.vessel.id,
                "port_id": observation.vessel.port_id,
                "location": WKTElement(
                    (
                        f"POINT({observation.vessel.position[0]} "
                        f"{observation.vessel.position[1]})"
                    ),
                    srid=4326,
                ),
                "speed_knots": observation.vessel.speed_knots,
                "heading_degrees": observation.vessel.heading,
                "recorded_at": observation.recorded_at,
                "data_source": observation.data_source,
                "is_simulated": True,
            }
            for observation in observations
        ]
        statement = insert(VesselPositionRecord).values(values)
        with session_scope(self._session_factory) as session:
            result = session.execute(
                statement.on_conflict_do_nothing(
                    index_elements=[VesselPositionRecord.position_id]
                ).returning(VesselPositionRecord.position_id)
            )
            return len(result.scalars().all())

    def list_observations(
        self,
        port_id: str,
        limit: int,
    ) -> list[VesselObservation]:
        statement = (
            select(
                VesselPositionRecord,
                VesselRecord,
                func.ST_X(VesselPositionRecord.location).label("longitude"),
                func.ST_Y(VesselPositionRecord.location).label("latitude"),
            )
            .join(
                VesselRecord,
                VesselRecord.vessel_id == VesselPositionRecord.vessel_id,
            )
            .where(VesselPositionRecord.port_id == port_id)
            .where(VesselPositionRecord.is_simulated.is_(True))
            .where(VesselRecord.is_simulated.is_(True))
            .order_by(
                VesselPositionRecord.recorded_at.desc(),
                VesselPositionRecord.position_id.desc(),
            )
            .limit(limit)
        )
        with session_scope(self._session_factory) as session:
            rows = list(session.execute(statement).all())
        rows.reverse()
        return [
            VesselObservation(
                position_id=position.position_id,
                recorded_at=position.recorded_at,
                data_source=position.data_source,
                vessel=Vessel(
                    id=vessel.vessel_id,
                    name=vessel.name,
                    type=vessel.vessel_type,
                    position=(longitude, latitude),
                    heading=position.heading_degrees,
                    speed_knots=position.speed_knots,
                    destination=vessel.destination,
                    estimated_arrival=vessel.estimated_arrival,
                    status=vessel.navigation_status,
                    port_id=position.port_id,
                ),
            )
            for position, vessel, longitude, latitude in rows
        ]
