from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import Engine
from sqlalchemy.exc import SQLAlchemyError
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes import router
from app.core.config import Settings, settings
from app.core.database import (
    create_database_engine,
    create_session_factory,
    database_is_healthy,
)
from app.models.responses import ErrorResponse
from app.repositories.database_repository import (
    DatabasePortsRepository,
    DatabaseStatisticsRepository,
    DatabaseVesselsRepository,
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
from app.services.errors import ResourceNotFoundError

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
    else:
        if engine is not None:
            raise ValueError("A database engine requires REPOSITORY_MODE=database")
        default_ports_repository = MockPortsRepository()
        default_vessels_repository = MockVesselsRepository()
        default_statistics_repository = MockStatisticsRepository()

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncGenerator[None, None]:
        try:
            yield
        finally:
            if engine is not None:
                engine.dispose()

    application = FastAPI(
        title=app_settings.app_name,
        version="1.0.0",
        description=(
            "PortSafe demonstration API. All port, vessel and statistics data "
            "are fictional and simulated."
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
    application.add_middleware(
        CORSMiddleware,
        allow_origins=app_settings.cors_origin_list,
        allow_credentials=False,
        allow_methods=["GET"],
        allow_headers=["*"],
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

    application.include_router(router, prefix=app_settings.api_prefix)
    return application


app = create_app()
