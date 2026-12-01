import os
from collections.abc import Generator
from datetime import date, datetime, timezone
from pathlib import Path
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from geoalchemy2.elements import WKTElement
import pytest
from sqlalchemy import Engine, delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.engine import make_url

from app.core.config import Settings
from app.core.database import (
    SessionFactory,
    create_database_engine,
    create_session_factory,
    database_is_healthy,
    session_scope,
)
from app.data.mock_data import PORTS, VESSELS
from app.main import app as mock_app
from app.main import create_app
from app.models.orm import (
    ExternalDataSnapshotRecord,
    ExternalProviderStatusRecord,
    PortRecord,
    PortStatisticRecord,
    VesselPositionRecord,
    VesselRecord,
)
from app.providers.demo_simulation_provider import DemoSimulationProvider
from app.providers.repository_provider import RepositoryVesselDataProvider
from app.repositories.database_observation_repository import (
    DatabaseVesselObservationRepository,
)
from app.repositories.database_analytics_repository import (
    DatabaseAnalyticsRepository,
)
from app.repositories.database_environmental_repository import (
    DatabaseEnvironmentalDataRepository,
)
from app.repositories.database_repository import (
    DatabasePortsRepository,
    DatabaseVesselsRepository,
)
from app.services.simulation_engine import SimulationEngine
from app.scripts.seed_demo_data import DATA_SOURCE, seed_demo_data
from app.scripts.seed_demo_analytics import (
    DATA_SOURCE as HISTORY_DATA_SOURCE,
    seed_demo_analytics,
)
from app.providers.environmental import Snapshot

API = "/api/v1"
BACKEND_DIR = Path(__file__).resolve().parents[1]
ALEMBIC_CONFIG = BACKEND_DIR / "alembic.ini"


def require_test_database_url() -> str:
    raw_url = os.getenv("PORTSAFE_TEST_DATABASE_URL")
    if not raw_url:
        pytest.skip(
            "Set PORTSAFE_TEST_DATABASE_URL to a dedicated local *_test database."
        )
    url = make_url(raw_url)
    if (
        url.drivername != "postgresql+psycopg"
        or url.host not in {"localhost", "127.0.0.1", "::1"}
        or url.database is None
        or not url.database.endswith("_test")
    ):
        pytest.fail(
            "Integration tests require a local PostgreSQL database whose name ends "
            "in '_test'; refusing to run against any other database."
        )
    return raw_url


def run_migration(engine: Engine, revision: str) -> None:
    configuration = Config(str(ALEMBIC_CONFIG))
    with engine.connect() as connection:
        configuration.attributes["connection"] = connection
        if revision == "base":
            command.downgrade(configuration, revision)
        else:
            command.upgrade(configuration, revision)


@pytest.fixture(scope="session")
def migrated_engine() -> Generator[Engine, None, None]:
    engine = create_database_engine(require_test_database_url())
    try:
        run_migration(engine, "head")
        yield engine
    finally:
        run_migration(engine, "base")
        engine.dispose()


@pytest.fixture
def session_factory(migrated_engine: Engine) -> SessionFactory:
    return create_session_factory(migrated_engine)


def test_database_connectivity(migrated_engine: Engine) -> None:
    assert database_is_healthy(migrated_engine)


def test_migrations_can_be_rolled_back_and_reapplied(migrated_engine: Engine) -> None:
    run_migration(migrated_engine, "base")
    run_migration(migrated_engine, "head")
    with migrated_engine.connect() as connection:
        assert connection.execute(
            select(func.to_regclass("public.ports"))
        ).scalar_one() == "ports"
        assert connection.execute(
            select(func.to_regclass("public.external_data_snapshots"))
        ).scalar_one() == "external_data_snapshots"


def test_database_repository_retrieves_seeded_ports_and_vessels(
    session_factory: SessionFactory,
) -> None:
    seed_demo_data(session_factory)
    ports = DatabasePortsRepository(session_factory)
    vessels = DatabaseVesselsRepository(session_factory)

    assert ports.get_port("halifax") == PORTS[0]
    assert vessels.get_vessel("ps-1042") == VESSELS[0]
    assert len(vessels.list_vessels()) == len(VESSELS)


def test_database_records_persist(session_factory: SessionFactory) -> None:
    port_id = f"test-{uuid4().hex}"
    record = PortRecord(
        port_id=port_id,
        name="Persistence Test",
        region="Test Region",
        country="Canada",
        timezone="UTC",
        location=WKTElement("POINT(-63.57 44.65)", srid=4326),
        map_zoom=10.0,
    )
    with session_scope(session_factory) as session:
        session.add(record)
    try:
        repository = DatabasePortsRepository(session_factory)
        assert repository.get_port(port_id) is not None
    finally:
        with session_factory() as session:
            with session.begin():
                session.delete(session.get(PortRecord, port_id))


def test_vessel_position_foreign_keys_are_enforced(
    session_factory: SessionFactory,
) -> None:
    position = VesselPositionRecord(
        position_id=uuid4(),
        vessel_id="missing-vessel",
        port_id="missing-port",
        location=WKTElement("POINT(-63.57 44.65)", srid=4326),
        speed_knots=1.0,
        heading_degrees=90.0,
        recorded_at=datetime.now(timezone.utc),
        data_source="test",
        is_simulated=True,
    )

    with pytest.raises(IntegrityError):
        with session_scope(session_factory) as session:
            session.add(position)


def test_vessel_position_coordinate_constraints_are_enforced(
    session_factory: SessionFactory,
) -> None:
    seed_demo_data(session_factory)
    position = VesselPositionRecord(
        position_id=uuid4(),
        vessel_id=VESSELS[0].id,
        port_id=VESSELS[0].port_id,
        location=WKTElement("POINT(-190 44)", srid=4326),
        speed_knots=1.0,
        heading_degrees=90.0,
        recorded_at=datetime.now(timezone.utc),
        data_source="test",
        is_simulated=True,
    )

    with pytest.raises(IntegrityError):
        with session_scope(session_factory) as session:
            session.add(position)


def test_spatial_positions_serialize_to_api_coordinates(
    session_factory: SessionFactory,
) -> None:
    seed_demo_data(session_factory)
    vessel = DatabaseVesselsRepository(session_factory).get_vessel("ps-1042")

    assert vessel is not None
    assert vessel.position == VESSELS[0].position


def test_simulated_positions_persist_and_form_playback_frames(
    session_factory: SessionFactory,
) -> None:
    seed_demo_data(session_factory)
    vessels_repository = DatabaseVesselsRepository(session_factory)
    observations_repository = DatabaseVesselObservationRepository(session_factory)
    engine = SimulationEngine(
        vessels_repository=vessels_repository,
        observation_repository=observations_repository,
        scenario_provider=DemoSimulationProvider(),
    )
    timestamp = datetime.now(timezone.utc)

    observations = engine.step(timestamp)
    duplicate_count = observations_repository.insert_many(observations)
    provider = RepositoryVesselDataProvider(
        vessels_repository,
        observations_repository,
    )
    frames = provider.history_frames("halifax", 500)

    assert duplicate_count == 0
    assert frames[-1].recorded_at == timestamp
    assert len(frames[-1].vessels) == 10
    assert all(vessel.status in {"Under way", "At anchor", "Moored"} for vessel in frames[-1].vessels)


def test_database_simulation_controls_publish_port_updates(
    session_factory: SessionFactory,
    migrated_engine: Engine,
) -> None:
    seed_demo_data(session_factory)
    database_app = create_app(
        settings_override=Settings(
            repository_mode="database",
            database_url=None,
            simulation_auto_start=False,
        ),
        database_engine=migrated_engine,
    )

    with TestClient(database_app) as client:
        initial_status = client.get(f"{API}/simulation/status").json()
        with client.websocket_connect(
            f"{API}/ws/vessels?port_id=halifax"
        ) as websocket:
            initial_snapshot = websocket.receive_json()
            started = client.post(f"{API}/simulation/start").json()
            paused = client.post(f"{API}/simulation/pause").json()
            reset = client.post(f"{API}/simulation/reset").json()
            update = websocket.receive_json()
        history = client.get(
            f"{API}/vessels/history",
            params={"port_id": "halifax", "limit": 500},
        ).json()

    assert initial_status["available"] is True
    assert initial_status["running"] is False
    assert initial_snapshot["type"] == "snapshot"
    assert started["running"] is True
    assert paused["running"] is False
    assert reset["running"] is False
    assert update["type"] == "vessel_update"
    assert update["portId"] == "halifax"
    assert update["simulated"] is True
    assert history["simulated"] is True
    assert any(frame["recordedAt"] == reset["lastUpdated"] for frame in history["data"])


def test_seed_script_is_idempotent(session_factory: SessionFactory) -> None:
    seed_demo_data(session_factory)
    seed_demo_data(session_factory)
    with session_factory() as session:
        counts = (
            session.scalar(
                select(func.count())
                .select_from(VesselRecord)
                .where(VesselRecord.data_source == DATA_SOURCE)
            ),
            session.scalar(
                select(func.count())
                .select_from(VesselPositionRecord)
                .where(VesselPositionRecord.data_source == DATA_SOURCE)
            ),
            session.scalar(
                select(func.count())
                .select_from(PortStatisticRecord)
                .where(PortStatisticRecord.data_source == DATA_SOURCE)
            ),
        )
    assert counts == (len(VESSELS), len(VESSELS), 3)


def test_30_day_analytics_seed_is_deterministic_and_idempotent(
    session_factory: SessionFactory,
) -> None:
    seed_demo_data(session_factory)
    seed_demo_analytics(session_factory, date(2026, 12, 1))

    def seeded_counts() -> tuple[int, int]:
        with session_factory() as session:
            return (
                session.scalar(
                    select(func.count())
                    .select_from(VesselPositionRecord)
                    .where(VesselPositionRecord.data_source == HISTORY_DATA_SOURCE)
                )
                or 0,
                session.scalar(
                    select(func.count())
                    .select_from(PortStatisticRecord)
                    .where(PortStatisticRecord.data_source == HISTORY_DATA_SOURCE)
                )
                or 0,
            )

    first_counts = seeded_counts()
    seed_demo_analytics(session_factory, date(2026, 12, 1))
    second_counts = seeded_counts()

    assert first_counts == (30 * len(VESSELS), 30 * len(PORTS))
    assert second_counts == first_counts
    with session_factory() as session:
        assert session.scalar(
            select(func.count())
            .select_from(VesselPositionRecord)
            .where(
                VesselPositionRecord.data_source == HISTORY_DATA_SOURCE,
                VesselPositionRecord.is_simulated.is_(True),
            )
        ) == first_counts[0]


def test_official_snapshot_and_provider_status_persist(
    session_factory: SessionFactory,
) -> None:
    seed_demo_data(session_factory)
    repository = DatabaseEnvironmentalDataRepository(session_factory)
    port_id = "halifax"
    dataset_code = f"test-{uuid4().hex}"
    now = datetime.now(timezone.utc)
    snapshot = Snapshot(
        payload={"availability": "available", "simulated": False},
        retrieved_at=now,
        observed_at=now,
    )
    repository.save_snapshot(port_id, "eccc", dataset_code, snapshot)
    loaded = repository.get_snapshot(port_id, "eccc", dataset_code)
    assert loaded is not None
    assert loaded.payload == snapshot.payload
    assert loaded.retrieved_at == now

    repository.save_provider_status(
        {
            "provider_id": "test-provider",
            "name": "Test official provider",
            "status": "available",
            "last_checked_at": now,
            "last_success_at": now,
            "data_updated_at": now,
            "message": None,
            "attribution": "Test attribution",
            "source_url": "https://example.test/data",
            "is_simulated": False,
        }
    )
    status = repository.get_provider_status("test-provider")
    assert status is not None
    assert status["status"] == "available"
    assert status["simulated"] is False

    with session_scope(session_factory) as session:
        session.execute(
            delete(ExternalDataSnapshotRecord).where(
                ExternalDataSnapshotRecord.dataset_code == dataset_code
            )
        )
        session.execute(
            delete(ExternalProviderStatusRecord).where(
                ExternalProviderStatusRecord.provider_id == "test-provider"
            )
        )


def test_database_api_preserves_mock_data_contracts(
    session_factory: SessionFactory,
    migrated_engine: Engine,
) -> None:
    seed_demo_data(session_factory)
    database_app = create_app(
        settings_override=Settings(
            repository_mode="database",
            database_url=None,
        ),
        database_engine=migrated_engine,
    )
    with TestClient(mock_app) as mock_client, TestClient(database_app) as db_client:
        for path in ("/ports", "/vessels", "/statistics?port_id=halifax"):
            assert db_client.get(f"{API}{path}").json() == mock_client.get(
                f"{API}{path}"
            ).json()
        status = db_client.get(f"{API}/status").json()

    assert status["repositoryMode"] == "database"
    assert status["databaseConnected"] is True
    assert status["dataSource"] == "postgresql"


def test_database_analytics_queries_are_simulated_and_port_filtered(
    session_factory: SessionFactory,
) -> None:
    seed_demo_data(session_factory)
    repository = DatabaseAnalyticsRepository(session_factory)
    today = datetime.now(timezone.utc).date()

    halifax = repository.get_position_summary("halifax", today, today)
    halifax_stats = repository.get_daily_port_statistics("halifax", today, today)
    halifax_types = repository.get_vessel_type_activity("halifax", today, today)
    saint_john = repository.get_position_summary("saint-john", today, today)
    empty_period = repository.get_position_summary(
        "halifax", today.replace(year=today.year - 1), today.replace(year=today.year - 1)
    )

    assert halifax.vessel_count == 10
    assert halifax.observation_count >= 10
    assert len(halifax_stats) == 1
    assert halifax_stats[0].arrivals == 18
    assert sum(item.vessel_count for item in halifax_types) == 10
    assert saint_john.vessel_count == 1
    assert empty_period.vessel_count == 0


def test_database_analytics_api_and_csv_use_aggregate_responses(
    session_factory: SessionFactory,
    migrated_engine: Engine,
) -> None:
    seed_demo_data(session_factory)
    database_app = create_app(
        settings_override=Settings(
            repository_mode="database",
            database_url=None,
            simulation_auto_start=False,
        ),
        database_engine=migrated_engine,
    )
    today = datetime.now(timezone.utc).date().isoformat()

    with TestClient(database_app) as client:
        overview = client.get(
            f"{API}/analytics/overview",
            params={
                "port_id": "halifax",
                "start_date": today,
                "end_date": today,
            },
        )
        report = client.get(
            f"{API}/analytics/report.csv",
            params={
                "port_id": "halifax",
                "start_date": today,
                "end_date": today,
            },
        )

    assert overview.status_code == 200
    assert overview.json()["simulated"] is True
    assert overview.json()["data"]["dataSource"] == "postgresql"
    assert overview.json()["data"]["vesselsObserved"]["value"] == 10
    assert report.status_code == 200
    assert report.headers["x-portsafe-simulated"] == "true"
    assert "ps-1042" not in report.text
