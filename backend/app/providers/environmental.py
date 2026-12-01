from datetime import datetime
from typing import Protocol

from app.models.domain import Port
from app.models.environmental import (
    AggregateTrafficData,
    OfficialTideData,
    OfficialWeatherData,
)


class WeatherProvider(Protocol):
    def fetch_weather(self, port: Port) -> OfficialWeatherData: ...


class WaterLevelProvider(Protocol):
    def fetch_tides(self, port: Port, days: int) -> OfficialTideData: ...


class AggregateTrafficProvider(Protocol):
    def fetch_traffic(self, port: Port) -> AggregateTrafficData: ...


class JsonHttpClient(Protocol):
    def get_json(self, url: str) -> object: ...


class Snapshot:
    def __init__(
        self,
        payload: dict[str, object],
        retrieved_at: datetime,
        observed_at: datetime | None,
    ) -> None:
        self.payload = payload
        self.retrieved_at = retrieved_at
        self.observed_at = observed_at
