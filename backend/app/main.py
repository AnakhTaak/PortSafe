from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
import asyncio
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.analytics_routes import router as analytics_router
from app.api.environmental_routes import router as environmental_router
from app.api.routes import router
from app.api.simulation_routes import router as simulation_router
from app.core.config import Settings, settings
from app.core.database import (
    create_database_engine,
    create_session_factory,
    database_is_healthy,
)
from app.data.mock_data import VESSELS
from app.models.domain import VesselObservation
from app.models.responses import ErrorResponse
from app.providers.demo_simulation_provider import DemoSimulationProvider
from app.providers.aishub_traffic import AISHubAggregateTrafficProvider
from app.providers.dfo_tides import DFOTidesProvider
from app.providers.eccc_weather import ECCCWeatherProvider
from app.providers.http_client import UrllibJsonHttpClient
from app.providers.repository_provider import (
    RecordedDemoProvider,
    RepositoryVesselDataProvider,
)
from app.repositories.database_repository import (
    DatabasePortsRepository,
    DatabaseStatisticsRepository,
    DatabaseVesselsRepository,
)
from app.repositories.database_observation_repository import (
    DatabaseVesselObservationRepository,
)
from app.repositories.database_analytics_repository import (
    DatabaseAnalyticsRepository,
)
from app.repositories.database_environmental_repository import (
    DatabaseEnvironmentalDataRepository,
)
from app.repositories.interfaces import (
    PortsRepository,
    StatisticsRepository,
    VesselsRepository,
)
from app.repositories.mock_repository import (
    MockPortsRepository,
    MockStatisticsRepository,
    MockVesselsRepository,
)
from app.repositories.mock_analytics_repository import MockAnalyticsRepository
from app.repositories.mock_environmental_repository import (
    MockEnvironmentalDataRepository,
)
from app.services.analytics_service import AnalyticsService
from app.services.environmental_service import OfficialEnvironmentalService
from app.services.errors import ResourceNotFoundError
from app.services.simulation_engine import SimulationEngine
from app.services.simulation_runtime import SimulationRuntime
from app.services.websocket_manager import VesselWebSocketManager

logger = logging.getLogger(__name__)


def create_app(
    ports_repository: PortsRepository | None = None,
    vessels_repository: VesselsRepository | None = None,
    statistics_repository: StatisticsRepository | None = None,
    settings_override: Settings | None = None,
    database_engine: Engine | None = None,
) -> FastAPI:
    app_settings = settings_override if settings_override is not None else settings
    engine = database_engine
    simulation_runtime: SimulationRuntime | None = None
    websocket_manager = VesselWebSocketManager()
    if app_settings.repository_mode == "database":
        if engine is None:
            if app_settings.database_url is None:
                raise ValueError(
                    "DATABASE_URL is required when REPOSITORY_MODE=database"
                )
            engine = create_database_engine(
                app_settings.database_url.get_secret_value()
            )
        session_factory = create_session_factory(engine)
        default_ports_repository: PortsRepository = DatabasePortsRepository(
            session_factory
        )
        default_vessels_repository: VesselsRepository = DatabaseVesselsRepository(
            session_factory
        )
        default_statistics_repository: StatisticsRepository = (
            DatabaseStatisticsRepository(session_factory)
        )
        observation_repository = DatabaseVesselObservationRepository(session_factory)
        analytics_repository = DatabaseAnalyticsRepository(session_factory)
        environmental_repository = DatabaseEnvironmentalDataRepository(
            session_factory
        )
        vessel_data_provider = RepositoryVesselDataProvider(
            default_vessels_repository,
            observation_repository,
        )

        async def publish_observations(
            observations: list[VesselObservation],
        ) -> None:
            grouped: dict[str, list[VesselObservation]] = {}
            for observation in observations:
                grouped.setdefault(observation.vessel.port_id, []).append(observation)
            for port_id, port_observations in grouped.items():
                frame = {
                    "type": "vessel_update",
                    "portId": port_id,
                    "recordedAt": port_observations[0].recorded_at.isoformat(),
                    "vessels": [
                        observation.vessel.model_dump(mode="json", by_alias=True)
                        for observation in port_observations
                    ],
                    "simulated": True,
                }
                await websocket_manager.broadcast(port_id, frame)

        simulation_runtime = SimulationRuntime(
            engine=SimulationEngine(
                vessels_repository=default_vessels_repository,
                observation_repository=observation_repository,
                scenario_provider=DemoSimulationProvider(),
                interval_seconds=app_settings.simulation_interval_seconds,
            ),
            interval_seconds=app_settings.simulation_interval_seconds,
            publish=publish_observations,
        )
    else:
        if engine is not None:
            raise ValueError("A database engine requires REPOSITORY_MODE=database")
        default_ports_repository = MockPortsRepository()
        default_vessels_repository = MockVesselsRepository()
        default_statistics_repository = MockStatisticsRepository()
        analytics_repository = MockAnalyticsRepository(
            default_vessels_repository,
            default_statistics_repository,
        )
        environmental_repository = MockEnvironmentalDataRepository()
        vessel_data_provider = RecordedDemoProvider(VESSELS)

    analytics_service = AnalyticsService(
        analytics_repository,
        data_source=(
            "postgresql"
            if app_settings.repository_mode == "database"
            else "mock"
        ),
    )
    official_http_client = UrllibJsonHttpClient(
        timeout_seconds=app_settings.official_data_timeout_seconds,
    )
    official_environmental_service = OfficialEnvironmentalService(
        repository=environmental_repository,
        weather_provider=ECCCWeatherProvider(official_http_client),
        water_level_provider=DFOTidesProvider(official_http_client),
        cache_seconds=app_settings.official_data_cache_seconds,
        enabled=app_settings.official_data_enabled,
        aggregate_traffic_provider=AISHubAggregateTrafficProvider(
            official_http_client,
            (
                app_settings.aishub_api_key.get_secret_value()
                if app_settings.aishub_api_key is not None
                else None
            ),
            enabled=app_settings.aishub_enabled,
        ),
        traffic_cache_seconds=app_settings.current_traffic_cache_seconds,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
        simulation_task: asyncio.Task[None] | None = None
        if simulation_runtime is not None:
            simulation_task = asyncio.create_task(simulation_runtime.run_loop())
            if app_settings.simulation_auto_start:
                await simulation_runtime.start()
        try:
            yield
        finally:
            if simulation_runtime is not None:
                simulation_runtime.stop()
            if simulation_task is not None:
                await asyncio.gather(simulation_task, return_exceptions=True)
            if engine is not None:
                engine.dispose()

    application = FastAPI(
        title=app_settings.app_name,
        version="1.0.0",
        description=(
            "PortSafe API with explicitly simulated vessel data and separately "
            "attributed official Canadian weather and water-level sources. "
            "No live vessel feeds are used."
        ),
        lifespan=lifespan,
    )
    application.state.repository_mode = app_settings.repository_mode
    application.state.database_engine = engine
    application.state.database_is_healthy = (
        lambda: database_is_healthy(engine) if engine is not None else False
    )
    application.state.ports_repository = (
        ports_repository
        if ports_repository is not None
        else default_ports_repository
    )
    application.state.vessels_repository = (
        vessels_repository
        if vessels_repository is not None
        else default_vessels_repository
    )
    application.state.statistics_repository = (
        statistics_repository
        if statistics_repository is not None
        else default_statistics_repository
    )
    application.state.analytics_service = analytics_service
    application.state.official_environmental_service = (
        official_environmental_service
    )
    application.state.vessel_data_provider = vessel_data_provider
    application.state.simulation_runtime = simulation_runtime
    application.state.simulation_interval_seconds = (
        app_settings.simulation_interval_seconds
    )
    application.state.websocket_manager = websocket_manager
    application.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET", "POST"],
        allow_headers=["*"],
        expose_headers=[
            "X-PortSafe-Simulated",
            "X-PortSafe-Data-Mode",
        ],
    )

    @application.exception_handler(StarletteHTTPException)
    async def http_error_handler(
        request: Request,
        exception: StarletteHTTPException,
    ) -> JSONResponse:
        logger.info("HTTP error at %s: %s", request.url.path, exception.detail)
        code = "not_found" if exception.status_code == 404 else "http_error"
        message = (
            exception.detail
            if isinstance(exception.detail, str)
            else "The request could not be completed."
        )
        response = ErrorResponse(error={"code": code, "message": message})
        return JSONResponse(
            status_code=exception.status_code,
            content=response.model_dump(by_alias=True),
            headers=exception.headers,
        )

    @application.exception_handler(ResourceNotFoundError)
    async def resource_not_found_handler(
        request: Request,
        exception: ResourceNotFoundError,
    ) -> JSONResponse:
        logger.info("Resource not found at %s: %s", request.url.path, exception)
        response = ErrorResponse(
            error={
                "code": "not_found",
                "message": str(exception),
            }
        )
        return JSONResponse(status_code=404, content=response.model_dump(by_alias=True))

    @application.exception_handler(SQLAlchemyError)
    async def database_error_handler(
        request: Request,
        _: SQLAlchemyError,
    ) -> JSONResponse:
        logger.error("Database request failed at %s", request.url.path)
        response = ErrorResponse(
            error={
                "code": "database_unavailable",
                "message": "The database request could not be completed.",
            }
        )
        return JSONResponse(
            status_code=503,
            content=response.model_dump(by_alias=True),
        )

    @application.exception_handler(RequestValidationError)
    async def validation_error_handler(
        request: Request,
        exception: RequestValidationError,
    ) -> JSONResponse:
        logger.info("Invalid request parameters at %s", request.url.path)
        response = ErrorResponse(
            error={
                "code": "validation_error",
                "message": "One or more request parameters are invalid.",
            }
        )
        return JSONResponse(
            status_code=422,
            content={
                **response.model_dump(by_alias=True),
                "details": exception.errors(),
            },
        )

    application.include_router(simulation_router, prefix=app_settings.api_prefix)
    application.include_router(environmental_router, prefix=app_settings.api_prefix)
    application.include_router(analytics_router, prefix=app_settings.api_prefix)
    application.include_router(router, prefix=app_settings.api_prefix)
    return application


app = create_app()
