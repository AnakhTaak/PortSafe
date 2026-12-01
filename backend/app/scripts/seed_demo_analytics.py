import argparse
from datetime import date, datetime, time, timedelta, timezone
from uuid import NAMESPACE_URL, uuid5

from geoalchemy2.elements import WKTElement
from sqlalchemy.dialects.postgresql import insert

from app.core.config import settings
from app.core.database import (
    SessionFactory,
    create_database_engine,
    create_session_factory,
    session_scope,
)
from app.data.mock_data import PORTS, STATISTICS, VESSELS
from app.models.orm import (
    PortStatisticRecord,
    VesselPositionRecord,
)

DATA_SOURCE = "portsafe-demo-history"
HISTORY_DAYS = 30


def seed_demo_analytics(
    session_factory: SessionFactory,
    as_of: date,
) -> None:
    with session_scope(session_factory) as session:
        for day_offset in range(HISTORY_DAYS - 1, -1, -1):
            sample_date = as_of - timedelta(days=day_offset)
            recorded_at = datetime.combine(
                sample_date,
                time.min,
                tzinfo=timezone.utc,
            )
            for port_index, port in enumerate(PORTS):
                stats = STATISTICS[port.id]
                phase = sample_date.toordinal() + port_index * 17
                statistic_id = uuid5(
                    NAMESPACE_URL,
                    f"{DATA_SOURCE}:statistics:{port.id}:{sample_date.isoformat()}",
                )
                statement = insert(PortStatisticRecord).values(
                    statistic_id=statistic_id,
                    port_id=port.id,
                    active_vessels=max(0, stats.active_vessels + phase % 9 - 4),
                    arrivals=max(0, stats.arrivals_today + phase % 7 - 3),
                    departures=max(0, stats.departures_today + (phase + 3) % 7 - 3),
                    average_turnaround_hours=max(
                        0.0,
                        stats.average_turnaround_hours
                        + ((phase % 11) - 5) * 0.6,
                    ),
                    recorded_at=recorded_at,
                    data_source=DATA_SOURCE,
                    is_simulated=True,
                )
                session.execute(
                    statement.on_conflict_do_nothing(
                        index_elements=[PortStatisticRecord.statistic_id]
                    )
                )

            for vessel_index, vessel in enumerate(VESSELS):
                position_id = uuid5(
                    NAMESPACE_URL,
                    f"{DATA_SOURCE}:position:{vessel.id}:{sample_date.isoformat()}",
                )
                phase = sample_date.toordinal() + vessel_index * 11
                speed = (
                    0.0
                    if vessel.status in {"At anchor", "Moored"}
                    else max(0.5, vessel.speed_knots + ((phase % 11) - 5) * 0.15)
                )
                heading = (vessel.heading + ((phase % 17) - 8) * 1.5) % 360
                statement = insert(VesselPositionRecord).values(
                    position_id=position_id,
                    vessel_id=vessel.id,
                    port_id=vessel.port_id,
                    location=WKTElement(
                        f"POINT({vessel.position[0]} {vessel.position[1]})",
                        srid=4326,
                    ),
                    speed_knots=speed,
                    heading_degrees=heading,
                    recorded_at=recorded_at,
                    data_source=DATA_SOURCE,
                    is_simulated=True,
                )
                session.execute(
                    statement.on_conflict_do_nothing(
                        index_elements=[VesselPositionRecord.position_id]
                    )
                )


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Seed 30 deterministic days of simulated analytics."
    )
    parser.add_argument(
        "--as-of",
        type=date.fromisoformat,
        default=datetime.now(timezone.utc).date(),
        help="UTC end date (YYYY-MM-DD), defaults to today in UTC.",
    )
    arguments = parser.parse_args()

    if settings.repository_mode != "database":
        raise RuntimeError(
            "Set REPOSITORY_MODE=database before seeding historical analytics."
        )
    if settings.database_url is None:
        raise RuntimeError("DATABASE_URL must be configured before seeding")
    engine = create_database_engine(settings.database_url.get_secret_value())
    try:
        seed_demo_analytics(create_session_factory(engine), arguments.as_of)
    finally:
        engine.dispose()
    print(
        f"Seeded {HISTORY_DAYS} days of explicitly simulated analytics "
        f"through {arguments.as_of.isoformat()}."
    )


if __name__ == "__main__":
    main()
