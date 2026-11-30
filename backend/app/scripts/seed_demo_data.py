from datetime import datetime, timezone
from uuid import NAMESPACE_URL, uuid5

from geoalchemy2.elements import WKTElement
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy import func

from app.core.config import settings
from app.core.database import (
    SessionFactory,
    create_database_engine,
    create_session_factory,
    session_scope,
)
from app.data.mock_data import PORTS, STATISTICS, VESSELS
from app.models.orm import PortRecord, PortStatisticRecord, VesselPositionRecord, VesselRecord

DATA_SOURCE = "portsafe-demo"
PORT_TIMEZONES = {
    "halifax": "America/Halifax",
    "saint-john": "America/Moncton",
    "vancouver": "America/Vancouver",
}


def seed_demo_data(session_factory: SessionFactory) -> None:
    recorded_at = datetime.now(timezone.utc)
    with session_scope(session_factory) as session:
        for port in PORTS:
            values = {
                "port_id": port.id,
                "name": port.name,
                "region": port.region,
                "country": "Canada",
                "timezone": PORT_TIMEZONES[port.id],
                "location": WKTElement(
                    f"POINT({port.position[0]} {port.position[1]})",
                    srid=4326,
                ),
                "map_zoom": port.zoom,
            }
            statement = insert(PortRecord).values(**values)
            session.execute(
                statement.on_conflict_do_update(
                    index_elements=[PortRecord.port_id],
                    set_={
                        **{
                            key: getattr(statement.excluded, key)
                            for key in values
                            if key != "port_id"
                        },
                        "updated_at": func.now(),
                    },
                )
            )

        for vessel in VESSELS:
            values = {
                "vessel_id": vessel.id,
                "name": vessel.name,
                "vessel_type": vessel.type,
                "navigation_status": vessel.status,
                "destination": vessel.destination,
                "estimated_arrival": vessel.estimated_arrival,
                "data_source": DATA_SOURCE,
                "is_simulated": True,
            }
            statement = insert(VesselRecord).values(**values)
            session.execute(
                statement.on_conflict_do_update(
                    index_elements=[VesselRecord.vessel_id],
                    set_={
                        **{
                            key: getattr(statement.excluded, key)
                            for key in values
                            if key != "vessel_id"
                        },
                        "updated_at": func.now(),
                    },
                )
            )

            position_id = uuid5(NAMESPACE_URL, f"{DATA_SOURCE}:{vessel.id}")
            position_values = {
                "position_id": position_id,
                "vessel_id": vessel.id,
                "port_id": vessel.port_id,
                "location": WKTElement(
                    f"POINT({vessel.position[0]} {vessel.position[1]})",
                    srid=4326,
                ),
                "speed_knots": vessel.speed_knots,
                "heading_degrees": vessel.heading,
                "recorded_at": recorded_at,
                "data_source": DATA_SOURCE,
                "is_simulated": True,
            }
            position_statement = insert(VesselPositionRecord).values(
                **position_values
            )
            session.execute(
                position_statement.on_conflict_do_update(
                    index_elements=[VesselPositionRecord.position_id],
                    set_={
                        key: getattr(position_statement.excluded, key)
                        for key in position_values
                        if key != "position_id"
                    },
                )
            )

        for port_id, statistic in STATISTICS.items():
            statistic_id = uuid5(NAMESPACE_URL, f"{DATA_SOURCE}:stats:{port_id}")
            values = {
                "statistic_id": statistic_id,
                "port_id": port_id,
                "active_vessels": statistic.active_vessels,
                "arrivals": statistic.arrivals_today,
                "departures": statistic.departures_today,
                "average_turnaround_hours": statistic.average_turnaround_hours,
                "recorded_at": recorded_at,
                "data_source": DATA_SOURCE,
                "is_simulated": True,
            }
            statement = insert(PortStatisticRecord).values(**values)
            session.execute(
                statement.on_conflict_do_update(
                    index_elements=[PortStatisticRecord.statistic_id],
                    set_={
                        key: getattr(statement.excluded, key)
                        for key in values
                        if key != "statistic_id"
                    },
                )
            )


def main() -> None:
    if settings.database_url is None:
        raise RuntimeError("DATABASE_URL must be configured before seeding")
    engine = create_database_engine(settings.database_url.get_secret_value())
    try:
        seed_demo_data(create_session_factory(engine))
    finally:
        engine.dispose()
    print("Seeded fictional PortSafe demonstration data.")


if __name__ == "__main__":
    main()
