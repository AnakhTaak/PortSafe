from typing import Generic, Literal, TypeVar

from pydantic import BaseModel

from app.models.domain import ApiModel

T = TypeVar("T")


class DataResponse(BaseModel, Generic[T]):
    data: T
    simulated: Literal[True] = True


class HealthResponse(BaseModel):
    status: Literal["ok"] = "ok"
    mode: Literal["simulation"] = "simulation"
    simulated: Literal[True] = True


class ServiceStatusResponse(ApiModel):
    status: Literal["operational"] = "operational"
    mode: Literal["simulation"] = "simulation"
    data_source: Literal["mock"] = "mock"
    simulated: Literal[True] = True


class ErrorDetail(ApiModel):
    code: str
    message: str


class ErrorResponse(ApiModel):
    error: ErrorDetail
    simulated: Literal[True] = True
