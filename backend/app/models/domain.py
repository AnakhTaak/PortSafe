from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

Identifier = Annotated[
    str,
    StringConstraints(
        min_length=1,
        max_length=64,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    ),
]

Longitude = Annotated[float, Field(ge=-180, le=180)]
Latitude = Annotated[float, Field(ge=-90, le=90)]
Position = tuple[Longitude, Latitude]


def to_camel(value: str) -> str:
    first, *rest = value.split("_")
    return first + "".join(part.capitalize() for part in rest)


class ApiModel(BaseModel):
    model_config = ConfigDict(
        alias_generator=to_camel,
        populate_by_name=True,
        serialize_by_alias=True,
    )


class Port(ApiModel):
    id: Identifier
    name: str = Field(min_length=1, max_length=120)
    region: str = Field(min_length=1, max_length=120)
    position: Position
    zoom: float = Field(ge=0, le=24)


class Vessel(ApiModel):
    id: Identifier
    name: str = Field(min_length=1, max_length=120)
    type: Literal["Container", "Cargo", "Tanker", "Passenger", "Other"]
    position: Position
    heading: float = Field(ge=0, lt=360)
    speed_knots: float = Field(ge=0, le=100)
    destination: str = Field(min_length=1, max_length=120)
    estimated_arrival: str = Field(min_length=1, max_length=40)
    status: Literal["Under way", "At anchor", "Moored"]
    port_id: Identifier


class VesselObservation(ApiModel):
    position_id: UUID
    vessel: Vessel
    recorded_at: datetime
    data_source: str = Field(min_length=1, max_length=64)
    simulated: Literal[True] = True


class ObservationFrame(ApiModel):
    recorded_at: datetime
    vessels: list[Vessel]
    simulated: Literal[True] = True


class SimulationStatus(ApiModel):
    available: bool
    running: bool
    interval_seconds: float = Field(gt=0, le=60)
    last_updated: datetime | None = None
    last_error: str | None = None
    simulated: Literal[True] = True


class PortStatistics(ApiModel):
    port_id: Identifier
    active_vessels: int = Field(ge=0)
    arrivals_today: int = Field(ge=0)
    departures_today: int = Field(ge=0)
    average_turnaround_hours: float = Field(ge=0)
    simulated: Literal[True] = True
