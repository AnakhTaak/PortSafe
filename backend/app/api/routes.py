from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query, Request

from app.core.dependencies import (
    get_port_service,
    get_statistics_service,
    get_vessel_service,
)
from app.models.domain import Port, PortStatistics, Vessel
from app.models.responses import DataResponse, HealthResponse, ServiceStatusResponse
from app.services.port_service import PortService
from app.services.statistics_service import StatisticsService
from app.services.vessel_service import VesselService

router = APIRouter()
IdentifierPath = Annotated[
    str,
    Path(
        min_length=1,
        max_length=64,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    ),
]


@router.get(
    "/health",
    response_model=HealthResponse,
    response_model_exclude_none=True,
)
def health(request: Request) -> HealthResponse:
    if request.app.state.repository_mode == "mock":
        return HealthResponse()
    connected = request.app.state.database_is_healthy()
    return HealthResponse(
        status="ok" if connected else "degraded",
        repository_mode="database",
        database_connected=connected,
    )


@router.get(
    "/status",
    response_model=ServiceStatusResponse,
    response_model_exclude_none=True,
)
def status(request: Request) -> ServiceStatusResponse:
    if request.app.state.repository_mode == "mock":
        return ServiceStatusResponse()
    connected = request.app.state.database_is_healthy()
    return ServiceStatusResponse(
        status="operational" if connected else "degraded",
        data_source="postgresql",
        repository_mode="database",
        database_connected=connected,
    )


@router.get("/ports", response_model=DataResponse[list[Port]])
def list_ports(
    service: Annotated[PortService, Depends(get_port_service)],
) -> DataResponse[list[Port]]:
    return DataResponse(data=service.list_ports())


@router.get("/ports/{port_id}", response_model=DataResponse[Port])
def get_port(
    port_id: IdentifierPath,
    service: Annotated[PortService, Depends(get_port_service)],
) -> DataResponse[Port]:
    return DataResponse(data=service.get_port(port_id))


@router.get("/vessels", response_model=DataResponse[list[Vessel]])
def list_vessels(
    service: Annotated[VesselService, Depends(get_vessel_service)],
    port_id: Annotated[
        str | None,
        Query(
            min_length=1,
            max_length=64,
            pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        ),
    ] = None,
    search: Annotated[str | None, Query(min_length=1, max_length=120)] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 100,
) -> DataResponse[list[Vessel]]:
    return DataResponse(
        data=service.list_vessels(port_id=port_id, search=search, limit=limit)
    )


@router.get("/vessels/{vessel_id}", response_model=DataResponse[Vessel])
def get_vessel(
    vessel_id: IdentifierPath,
    service: Annotated[VesselService, Depends(get_vessel_service)],
) -> DataResponse[Vessel]:
    return DataResponse(data=service.get_vessel(vessel_id))


@router.get("/statistics", response_model=DataResponse[PortStatistics])
def get_statistics(
    service: Annotated[StatisticsService, Depends(get_statistics_service)],
    port_id: Annotated[
        str,
        Query(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$"),
    ] = "halifax",
) -> DataResponse[PortStatistics]:
    return DataResponse(data=service.get_statistics(port_id))
