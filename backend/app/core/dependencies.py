from typing import Annotated

from fastapi import Depends, Request

from app.services.analytics_service import AnalyticsService
from app.services.environmental_service import OfficialEnvironmentalService
from app.repositories.interfaces import (
    PortsRepository,
    StatisticsRepository,
    VesselsRepository,
)
from app.services.port_service import PortService
from app.services.statistics_service import StatisticsService
from app.services.vessel_service import VesselService


def get_ports_repository(request: Request) -> PortsRepository:
    return request.app.state.ports_repository


def get_vessels_repository(request: Request) -> VesselsRepository:
    return request.app.state.vessels_repository


def get_statistics_repository(request: Request) -> StatisticsRepository:
    return request.app.state.statistics_repository


def get_analytics_service(request: Request) -> AnalyticsService:
    return request.app.state.analytics_service


def get_official_environmental_service(
    request: Request,
) -> OfficialEnvironmentalService:
    return request.app.state.official_environmental_service


def get_port_service(
    repository: Annotated[PortsRepository, Depends(get_ports_repository)],
) -> PortService:
    return PortService(repository)


def get_vessel_service(
    repository: Annotated[VesselsRepository, Depends(get_vessels_repository)],
) -> VesselService:
    return VesselService(repository)


def get_statistics_service(
    repository: Annotated[
        StatisticsRepository, Depends(get_statistics_repository)
    ],
) -> StatisticsService:
    return StatisticsService(repository)
