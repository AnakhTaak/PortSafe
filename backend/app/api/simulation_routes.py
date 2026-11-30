from functools import partial
from typing import Annotated

from fastapi import APIRouter, HTTPException, Path, Query, Request, WebSocket
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool
from starlette.websockets import WebSocketDisconnect

from app.models.domain import ObservationFrame, SimulationStatus
from app.models.responses import DataResponse
from app.services.errors import ResourceNotFoundError
from app.services.simulation_runtime import SimulationRuntime
from app.services.websocket_manager import VesselWebSocketManager

router = APIRouter()
IdentifierPath = Annotated[
    str,
    Path(
        min_length=1,
        max_length=64,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    ),
]


def _runtime(request: Request) -> SimulationRuntime:
    runtime = request.app.state.simulation_runtime
    if runtime is None:
        raise HTTPException(
            status_code=503,
            detail="Dynamic simulation is unavailable in this repository mode.",
        )
    return runtime


@router.get(
    "/simulation/status",
    response_model=SimulationStatus,
)
def simulation_status(request: Request) -> SimulationStatus:
    runtime: SimulationRuntime | None = request.app.state.simulation_runtime
    if runtime is not None:
        return runtime.status()
    return SimulationStatus(
        available=False,
        running=False,
        interval_seconds=request.app.state.simulation_interval_seconds,
    )


@router.post(
    "/simulation/start",
    response_model=SimulationStatus,
)
async def start_simulation(request: Request) -> SimulationStatus:
    return await _runtime(request).start()


@router.post(
    "/simulation/pause",
    response_model=SimulationStatus,
)
async def pause_simulation(request: Request) -> SimulationStatus:
    return await _runtime(request).pause()


@router.post(
    "/simulation/reset",
    response_model=SimulationStatus,
)
async def reset_simulation(request: Request) -> SimulationStatus:
    return await _runtime(request).reset()


@router.get(
    "/vessels/history",
    response_model=DataResponse[list[ObservationFrame]],
)
def vessel_history(
    request: Request,
    port_id: Annotated[
        str,
        Query(
            min_length=1,
            max_length=64,
            pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        ),
    ] = "halifax",
    limit: Annotated[int, Query(ge=1, le=10_000)] = 2_000,
) -> DataResponse[list[ObservationFrame]]:
    if request.app.state.ports_repository.get_port(port_id) is None:
        raise ResourceNotFoundError("Port", port_id)
    provider = request.app.state.vessel_data_provider
    return DataResponse(data=provider.history_frames(port_id, limit))


@router.websocket("/ws/vessels")
async def vessel_updates(
    websocket: WebSocket,
    port_id: Annotated[
        str,
        Query(
            min_length=1,
            max_length=64,
            pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        ),
    ] = "halifax",
) -> None:
    app = websocket.app
    manager: VesselWebSocketManager = app.state.websocket_manager
    try:
        port = await run_in_threadpool(
            app.state.ports_repository.get_port,
            port_id,
        )
        if port is None:
            await websocket.close(code=1008, reason="Unknown port subscription")
            return
        vessels = await run_in_threadpool(
            partial(app.state.vessel_data_provider.current_vessels, port_id)
        )
        runtime: SimulationRuntime | None = app.state.simulation_runtime
        recorded_at = runtime.status().last_updated if runtime is not None else None
        if recorded_at is None:
            frames = await run_in_threadpool(
                partial(app.state.vessel_data_provider.history_frames, port_id, 100)
            )
            if frames:
                recorded_at = frames[-1].recorded_at
    except SQLAlchemyError:
        await websocket.close(code=1013, reason="Data service unavailable")
        return

    await manager.connect(port_id, websocket)
    try:
        await websocket.send_json(
            {
                "type": "snapshot",
                "portId": port_id,
                "recordedAt": (
                    recorded_at.isoformat()
                    if recorded_at is not None
                    else None
                ),
                "vessels": [
                    vessel.model_dump(mode="json", by_alias=True)
                    for vessel in vessels
                ],
                "simulated": True,
            }
        )
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        pass
    finally:
        manager.disconnect(port_id, websocket)
