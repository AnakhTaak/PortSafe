from typing import Generic, Literal, TypeVar

from pydantic import BaseModel

from app.models.domain import ApiModel

T = TypeVar("T")


class DataResponse(BaseModel, Generic[T]):
    data: T
    simulated: Literal[True] = True


class HealthResponse(ApiModel):
    status: Literal["ok", "degraded"] = "ok"
    mode: Literal["simulation"] = "simulation"
    simulated: Literal[True] = True
    repository_mode: Literal["mock", "database"] | None = None
    database_connected: bool | None = None


class ServiceStatusResponse(ApiModel):
    status: Literal["operational", "degraded"] = "operational"
    mode: Literal["simulation"] = "simulation"
    data_source: Literal["mock", "postgresql"] = "mock"
    simulated: Literal[True] = True
    repository_mode: Literal["mock", "database"] | None = None
    database_connected: bool | None = None


class ErrorDetail(ApiModel):
    code: str
    message: str


class ErrorResponse(ApiModel):
    error: ErrorDetail
    simulated: Literal[True] = True
