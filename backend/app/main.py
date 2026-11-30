import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

from app.api.routes import router
from app.core.config import settings
from app.models.responses import ErrorResponse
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
) -> FastAPI:
    application = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description=(
            "PortSafe demonstration API. All port, vessel and statistics data "
            "are fictional and simulated."
        ),
    )
    application.state.ports_repository = ports_repository or MockPortsRepository()
    application.state.vessels_repository = vessels_repository or MockVesselsRepository()
    application.state.statistics_repository = (
        statistics_repository or MockStatisticsRepository()
    )
    application.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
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

    application.include_router(router, prefix=settings.api_prefix)
    return application


app = create_app()
