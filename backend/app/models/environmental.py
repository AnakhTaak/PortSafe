from datetime import datetime
from typing import Generic, Literal, TypeVar

from pydantic import Field, HttpUrl

from app.models.domain import ApiModel, Identifier

ProviderState = Literal[
    "not_checked",
    "available",
    "partial",
    "stale",
    "unavailable",
]
DataAvailability = Literal["available", "partial", "stale", "unavailable"]
T = TypeVar("T")


class OfficialProviderStatus(ApiModel):
    provider_id: str
    name: str
    status: ProviderState
    last_checked_at: datetime | None = None
    last_success_at: datetime | None = None
    data_updated_at: datetime | None = None
    age_seconds: int | None = Field(default=None, ge=0)
    message: str | None = None
    attribution: str
    source_url: HttpUrl
    simulated: Literal[False] = False


class CurrentWeather(ApiModel):
    station_name: str
    station_code: str | None = None
    distance_km: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    observed_at: datetime
    condition: str | None = None
    temperature_c: float | None = Field(default=None, allow_inf_nan=False)
    wind_speed_kmh: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    wind_direction: str | None = None
    wind_bearing_degrees: float | None = Field(
        default=None, ge=0, lt=360, allow_inf_nan=False
    )
    wind_gust_kmh: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    pressure_kpa: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    humidity_percent: float | None = Field(default=None, ge=0, le=100)


class WeatherForecastPeriod(ApiModel):
    period: str
    summary: str | None = None
    temperature_high_c: float | None = Field(default=None, allow_inf_nan=False)
    temperature_low_c: float | None = Field(default=None, allow_inf_nan=False)
    wind: str | None = None
    precipitation: str | None = None


class MarineWindForecast(ApiModel):
    area_name: str
    period: str | None = None
    forecast: str


class MarineWarning(ApiModel):
    area_name: str
    name: str
    status: str


class MarineForecast(ApiModel):
    area_name: str
    issued_at: datetime | None = None
    wind: list[MarineWindForecast] = Field(default_factory=list)
    wave_summary: str | None = None
    wave_issued_at: datetime | None = None
    warnings: list[MarineWarning] = Field(default_factory=list)


class OfficialWeatherData(ApiModel):
    port_id: Identifier
    availability: DataAvailability
    retrieved_at: datetime
    latest_observation_at: datetime | None = None
    current: CurrentWeather | None = None
    forecast: list[WeatherForecastPeriod] = Field(default_factory=list)
    marine: MarineForecast | None = None
    message: str | None = None
    attribution: str
    source_url: HttpUrl
    simulated: Literal[False] = False


class WaterLevelPoint(ApiModel):
    event_at: datetime
    value_metres: float = Field(allow_inf_nan=False)
    quality_flag: str | None = None
    reviewed: bool | None = None


class OfficialTideData(ApiModel):
    port_id: Identifier
    availability: DataAvailability
    station_name: str
    station_code: str
    station_id: str
    range_days: int = Field(ge=1, le=7)
    retrieved_at: datetime
    latest_observation_at: datetime | None = None
    observations: list[WaterLevelPoint] = Field(default_factory=list)
    predictions: list[WaterLevelPoint] = Field(default_factory=list)
    high_low_predictions: list[WaterLevelPoint] = Field(default_factory=list)
    message: str | None = None
    attribution: str
    source_url: HttpUrl
    units: Literal["m"] = "m"
    simulated: Literal[False] = False


class AggregateTrafficData(ApiModel):
    port_id: Identifier
    availability: DataAvailability
    retrieved_at: datetime
    latest_observation_at: datetime | None = None
    commercial_vessels: int | None = Field(default=None, ge=0)
    cargo_vessels: int | None = Field(default=None, ge=0)
    tanker_vessels: int | None = Field(default=None, ge=0)
    passenger_vessels: int | None = Field(default=None, ge=0)
    other_commercial_vessels: int | None = Field(default=None, ge=0)
    underway_vessels: int | None = Field(default=None, ge=0)
    anchored_or_moored_vessels: int | None = Field(default=None, ge=0)
    congestion_indicator: float | None = Field(default=None, ge=0, allow_inf_nan=False)
    message: str | None = None
    attribution: str
    source_url: HttpUrl
    note: str
    simulated: Literal[False] = False


class OfficialDataEnvelope(ApiModel, Generic[T]):
    data: T
    data_mode: Literal["official"] = "official"
    provider_status: list[OfficialProviderStatus] = Field(default_factory=list)
    generated_at: datetime
    simulated: Literal[False] = False
