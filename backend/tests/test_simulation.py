import asyncio
from datetime import datetime, timedelta, timezone
from uuid import uuid4

from fastapi.testclient import TestClient
import pytest
from pydantic import ValidationError
from starlette.websockets import WebSocketDisconnect

from app.core.config import Settings
from app.data.mock_data import VESSELS
from app.main import create_app
from app.models.domain import Vessel, VesselObservation
from app.providers.demo_simulation_provider import DemoSimulationProvider
from app.repositories.mock_observation_repository import (
    MockVesselObservationRepository,
)
from app.repositories.mock_repository import MockVesselsRepository
from app.services.simulation_engine import SimulationEngine
from app.services.simulation_runtime import SimulationRuntime
from app.services.websocket_manager import VesselWebSocketManager

API = "/api/v1"


def create_engine(
    observation_repository: MockVesselObservationRepository | None = None,
) -> tuple[SimulationEngine, MockVesselObservationRepository]:
    observations = observation_repository or MockVesselObservationRepository()
    engine = SimulationEngine(
        vessels_repository=MockVesselsRepository(),
        observation_repository=observations,
        scenario_provider=DemoSimulationProvider(),
    )
    return engine, observations


def test_simulation_advances_underway_vessels_and_holds_anchored_vessels() -> None:
    engine, _ = create_engine()
    timestamp = datetime(2026, 1, 1, tzinfo=timezone.utc)

    first = engine.step(timestamp)
    second = engine.step(timestamp + timedelta(seconds=5))
    first_by_id = {item.vessel.id: item.vessel for item in first}
    second_by_id = {item.vessel.id: item.vessel for item in second}

    assert second_by_id["ps-1042"].position != first_by_id["ps-1042"].position
    assert second_by_id["ps-1042"].heading != first_by_id["ps-1042"].heading
    assert second_by_id["ps-1042"].speed_knots != first_by_id["ps-1042"].speed_knots
    assert second_by_id["ps-1217"].position == first_by_id["ps-1217"].position
    assert second_by_id["ps-1217"].speed_knots == 0
    assert all(item.simulated is True for item in second)


def test_simulation_observation_ids_make_reinsertion_idempotent() -> None:
    engine, observations = create_engine()
    generated = engine.step(datetime(2026, 1, 1, tzinfo=timezone.utc))

    assert observations.insert_many(generated) == 0
    assert len(observations.list_observations("halifax", 1_000)) == 10


def test_reset_returns_to_demo_positions_without_deleting_history() -> None:
    engine, observations = create_engine()
    engine.step(datetime(2026, 1, 1, tzinfo=timezone.utc))

    reset = engine.reset(datetime(2026, 1, 1, 0, 1, tzinfo=timezone.utc))
    reset_by_id = {item.vessel.id: item.vessel for item in reset}
    expected_by_id = {vessel.id: vessel for vessel in VESSELS}

    assert reset_by_id["ps-1042"].position == expected_by_id["ps-1042"].position
    assert len(observations.list_observations("halifax", 1_000)) == 20
    assert reset[0].position_id != observations.list_observations(
        "halifax",
        1_000,
    )[0].position_id


def test_simulation_rejects_naive_timestamps() -> None:
    engine, _ = create_engine()

    with pytest.raises(ValueError, match="include a timezone"):
        engine.step(datetime(2026, 1, 1))


def test_observation_validation_rejects_invalid_position_and_heading() -> None:
    invalid_vessel = VESSELS[0].model_dump()
    invalid_vessel["position"] = (190, 44)
    invalid_vessel["heading"] = 360

    with pytest.raises(ValidationError):
        VesselObservation(
            position_id=uuid4(),
            vessel=Vessel.model_validate(invalid_vessel),
            recorded_at=datetime.now(timezone.utc),
            data_source="test",
        )


def test_runtime_reports_persistence_failures() -> None:
    class FailingRepository(MockVesselObservationRepository):
        def insert_many(self, observations: list[VesselObservation]) -> int:
            raise RuntimeError("storage unavailable")

    engine, _ = create_engine(FailingRepository())

    async def publish(_: list[VesselObservation]) -> None:
        return None

    runtime = SimulationRuntime(engine, 5, publish)

    with pytest.raises(RuntimeError, match="storage unavailable"):
        asyncio.run(runtime.reset())
    assert runtime.status().last_error == "Simulation reset could not be persisted."
    assert runtime.status().running is False


def test_runtime_start_pause_and_reset_lifecycle() -> None:
    engine, _ = create_engine()
    published: list[list[VesselObservation]] = []

    async def publish(observations: list[VesselObservation]) -> None:
        published.append(observations)

    runtime = SimulationRuntime(engine, 5, publish)

    async def exercise() -> None:
        assert (await runtime.start()).running is True
        assert (await runtime.pause()).running is False
        reset_status = await runtime.reset()
        assert reset_status.running is False
        assert reset_status.last_updated is not None

    asyncio.run(exercise())
    assert len(published) == 1


def test_history_and_simulation_endpoints_in_mock_mode() -> None:
    application = create_app(
        settings_override=Settings(
            repository_mode="mock",
            simulation_auto_start=False,
        )
    )

    with TestClient(application) as client:
        status = client.get(f"{API}/simulation/status")
        history = client.get(f"{API}/vessels/history")
        unavailable = client.post(f"{API}/simulation/start")
        invalid_history = client.get(
            f"{API}/vessels/history",
            params={"port_id": "invalid id"},
        )
        unknown_port_history = client.get(
            f"{API}/vessels/history",
            params={"port_id": "unknown-port"},
        )

    assert status.status_code == 200
    assert status.json()["available"] is False
    assert history.json() == {"data": [], "simulated": True}
    assert unavailable.status_code == 503
    assert unavailable.json()["error"]["code"] == "http_error"
    assert invalid_history.status_code == 422
    assert unknown_port_history.status_code == 404


def test_websocket_sends_simulated_port_snapshot_and_cleans_up() -> None:
    application = create_app(
        settings_override=Settings(
            repository_mode="mock",
            simulation_auto_start=False,
        )
    )

    with TestClient(application) as client:
        with client.websocket_connect(
            f"{API}/ws/vessels?port_id=halifax"
        ) as websocket:
            snapshot = websocket.receive_json()
            assert application.state.websocket_manager.connection_count == 1
            assert snapshot["type"] == "snapshot"
            assert snapshot["portId"] == "halifax"
            assert snapshot["simulated"] is True
            assert len(snapshot["vessels"]) == 10
        assert application.state.websocket_manager.connection_count == 0


def test_websocket_rejects_unknown_port_subscription() -> None:
    application = create_app(
        settings_override=Settings(
            repository_mode="mock",
            simulation_auto_start=False,
        )
    )

    with TestClient(application) as client:
        with pytest.raises(WebSocketDisconnect):
            with client.websocket_connect(
                f"{API}/ws/vessels?port_id=unknown-port"
            ) as websocket:
                websocket.receive_json()


def test_websocket_manager_removes_clients_when_send_fails() -> None:
    class UnavailableSocket:
        async def accept(self) -> None:
            return None

        async def send_json(self, _: dict[str, object]) -> None:
            raise OSError("connection closed")

    manager = VesselWebSocketManager()
    socket = UnavailableSocket()

    async def exercise() -> None:
        await manager.connect("halifax", socket)  # type: ignore[arg-type]
        await manager.broadcast("halifax", {"type": "vessel_update"})

    asyncio.run(exercise())

    assert manager.connection_count == 0
