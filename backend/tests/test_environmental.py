from datetime import datetime, timedelta, timezone
from urllib.parse import parse_qs, urlparse

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.data.mock_data import PORTS
from app.main import create_app
from app.models.environmental import (
    CurrentWeather,
    OfficialTideData,
    OfficialWeatherData,
    WaterLevelPoint,
    WeatherForecastPeriod,
)
from app.providers.dfo_tides import DFOTidesProvider
from app.providers.aishub_traffic import AISHubAggregateTrafficProvider
from app.providers.eccc_weather import ECCCWeatherProvider
from app.providers.environmental import Snapshot
from app.providers.http_client import ProviderUnavailableError
from app.repositories.mock_environmental_repository import (
    MockEnvironmentalDataRepository,
)
from app.services.environmental_service import OfficialEnvironmentalService

API = "/api/v1/environmental"


class FakeWeatherProvider:
    def __init__(self) -> None:
        self.fail = False

    def fetch_weather(self, port) -> OfficialWeatherData:
        if self.fail:
            raise ProviderUnavailableError("test provider outage")
        observed_at = datetime.now(timezone.utc)
        return OfficialWeatherData(
            port_id=port.id,
            availability="available",
            retrieved_at=observed_at,
            latest_observation_at=observed_at,
            current=CurrentWeather(
                station_name="Test station",
                observed_at=observed_at,
                temperature_c=8.5,
            ),
            forecast=[WeatherForecastPeriod(period="Today")],
            attribution="Test attribution",
            source_url="https://example.test/weather",
        )


class FakeTideProvider:
    def fetch_tides(self, port, days: int) -> OfficialTideData:
        now = datetime.now(timezone.utc)
        return OfficialTideData(
            port_id=port.id,
            availability="available",
            station_name="Test station",
            station_code="00000",
            station_id="test-station",
            range_days=days,
            retrieved_at=now,
            latest_observation_at=now,
            observations=[
                WaterLevelPoint(event_at=now, value_metres=1.2, quality_flag="1")
            ],
            predictions=[
                WaterLevelPoint(
                    event_at=now + timedelta(hours=1),
                    value_metres=1.4,
                )
            ],
            attribution="Test attribution",
            source_url="https://example.test/tides",
        )


class FakeAggregateTrafficProvider:
    def __init__(self) -> None:
        self.fail = False

    def fetch_traffic(self, port):
        if self.fail:
            raise ProviderUnavailableError("test traffic outage")
        now = datetime.now(timezone.utc)
        from app.models.environmental import AggregateTrafficData
        return AggregateTrafficData(
            port_id=port.id,
            availability="available",
            retrieved_at=now,
            latest_observation_at=now - timedelta(minutes=2),
            commercial_vessels=12,
            cargo_vessels=6,
            tanker_vessels=3,
            passenger_vessels=2,
            other_commercial_vessels=1,
            underway_vessels=8,
            anchored_or_moored_vessels=4,
            attribution="Data: AISHub contributors",
            source_url="https://www.aishub.net",
            note="Aggregate count; individual vessel identities and positions were discarded.",
        )


class ScriptedJsonClient:
    def __init__(self, responses: list[object]) -> None:
        self.responses = iter(responses)
        self.urls: list[str] = []

    def get_json(self, url: str) -> object:
        self.urls.append(url)
        return next(self.responses)


def _weather_feature() -> dict[str, object]:
    observed_at = datetime.now(timezone.utc).isoformat()
    return {
        "type": "Feature",
        "id": "ns-40",
        "geometry": {"type": "Point", "coordinates": [-63.6, 44.65]},
        "properties": {
            "currentConditions": {
                "timestamp": {"en": observed_at},
                "station": {
                    "value": {"en": "Shearwater Airport"},
                    "code": {"en": "yaw"},
                },
                "temperature": {"value": {"en": 6}},
                "condition": {"en": "Cloudy"},
                "wind": {
                    "speed": {"value": {"en": 15}},
                    "direction": {"value": {"en": "W"}},
                    "bearing": {"value": {"en": 270}},
                    "gust": {"value": {"en": 25}},
                },
                "pressure": {"value": {"en": 100}},
                "relativeHumidity": {"value": {"en": 70}},
            },
            "forecastGroup": {
                "forecasts": [
                    {
                        "period": {"textForecastName": {"en": "Tonight"}},
                        "temperatures": {
                            "temperature": [
                                {"class": {"en": "low"}, "value": {"en": 2}}
                            ]
                        },
                        "textSummary": {"en": "Cloudy periods."},
                    }
                ]
            },
        },
    }


def _marine_feature() -> dict[str, object]:
    return {
        "properties": {
            "area": {"value": {"en": "Halifax Harbour and Approaches"}},
            "regularForecast": {
                "issuedDatetimeUTC": "2026-12-01T07:00:00Z",
                "locations": [
                    {
                        "name": {"en": "Halifax Harbour"},
                        "weatherCondition": {
                            "periodOfCoverage": {"en": "Today"},
                            "wind": {"en": "Wind west 15 knots."},
                        },
                    }
                ],
            },
            "waveForecast": {
                "issuedDatetimeUTC": "2026-12-01T06:00:00Z",
                "locations": [
                    {
                        "weatherCondition": {
                            "textSummary": {"en": "Seas 1 to 2 metres."}
                        }
                    }
                ],
            },
            "warnings": {
                "locations": [
                    {
                        "name": {"en": "Halifax Harbour"},
                        "events": [
                            {
                                "name": {"en": "Gale warning"},
                                "status": {"en": "IN EFFECT"},
                            }
                        ],
                    }
                ]
            },
        }
    }


def _service(
    weather_provider: FakeWeatherProvider | None = None,
) -> tuple[OfficialEnvironmentalService, MockEnvironmentalDataRepository]:
    repository = MockEnvironmentalDataRepository()
    service = OfficialEnvironmentalService(
        repository=repository,
        weather_provider=weather_provider or FakeWeatherProvider(),
        water_level_provider=FakeTideProvider(),
        cache_seconds=300,
        aggregate_traffic_provider=FakeAggregateTrafficProvider(),
        traffic_cache_seconds=60,
    )
    return service, repository


def test_eccc_provider_normalizes_current_forecast_and_unmodified_warnings() -> None:
    client = ScriptedJsonClient(
        [
            {"features": [_weather_feature()]},
            _marine_feature(),
        ]
    )
    data = ECCCWeatherProvider(client).fetch_weather(PORTS[0])

    assert data.availability == "available"
    assert data.current is not None
    assert data.current.station_name == "Shearwater Airport"
    assert data.current.temperature_c == 6
    assert data.forecast[0].period == "Tonight"
    assert data.marine is not None
    assert data.marine.wave_summary == "Seas 1 to 2 metres."
    assert data.marine.warnings[0].status == "IN EFFECT"
    assert data.simulated is False


def test_dfo_provider_requests_separate_observed_and_predicted_series() -> None:
    now = datetime.now(timezone.utc)
    client = ScriptedJsonClient(
        [
            [
                {
                    "eventDate": (now - timedelta(hours=1)).isoformat(),
                    "value": 1.15,
                    "qcFlagCode": "1",
                    "reviewed": True,
                }
            ],
            [
                {
                    "eventDate": (now + timedelta(hours=1)).isoformat(),
                    "value": 1.32,
                    "qcFlagCode": "2",
                    "reviewed": False,
                }
            ],
            [
                {
                    "eventDate": (now + timedelta(hours=2)).isoformat(),
                    "value": 1.6,
                    "qcFlagCode": "2",
                    "reviewed": False,
                }
            ],
        ]
    )
    data = DFOTidesProvider(client).fetch_tides(PORTS[0], days=3)

    assert data.availability == "available"
    assert data.station_code == "00490"
    assert data.observations[0].value_metres == 1.15
    assert data.predictions[0].value_metres == 1.32
    assert data.high_low_predictions[0].value_metres == 1.6
    series_codes = [
        parse_qs(urlparse(url).query)["time-series-code"][0]
        for url in client.urls
    ]
    assert series_codes == ["wlo", "wlp", "wlp-hilo"]
    assert all("SIXTY_MINUTES" in url for url in client.urls[:2])
    assert data.simulated is False


def test_official_api_response_is_explicitly_non_simulated() -> None:
    service, _ = _service()
    app = create_app(settings_override=Settings(repository_mode="mock"))
    app.state.official_environmental_service = service

    with TestClient(app) as client:
        response = client.get(f"{API}/weather/halifax")

    assert response.status_code == 200
    body = response.json()
    assert body["dataMode"] == "official"
    assert body["simulated"] is False
    assert body["data"]["current"]["stationName"] == "Test station"
    assert body["providerStatus"][0]["status"] == "available"


def test_tide_days_are_validated_and_unknown_port_is_not_found() -> None:
    service, _ = _service()
    app = create_app(settings_override=Settings(repository_mode="mock"))
    app.state.official_environmental_service = service

    with TestClient(app) as client:
        invalid_days = client.get(f"{API}/tides/halifax?days=8")
        unknown_port = client.get(f"{API}/tides/not-a-port")

    assert invalid_days.status_code == 422
    assert unknown_port.status_code == 404


def test_unavailable_provider_returns_stale_cached_snapshot_explicitly() -> None:
    provider = FakeWeatherProvider()
    service, repository = _service(provider)
    original, _ = service.get_weather(PORTS[0])
    snapshot = repository.get_snapshot("halifax", "eccc", "weather")
    assert snapshot is not None
    repository.save_snapshot(
        "halifax",
        "eccc",
        "weather",
        Snapshot(
            snapshot.payload,
            datetime.now(timezone.utc) - timedelta(hours=1),
            snapshot.observed_at,
        ),
    )
    provider.fail = True

    stale, statuses = service.get_weather(PORTS[0])

    assert original.availability == "available"
    assert stale.availability == "stale"
    assert stale.current is not None
    assert statuses[0].status == "stale"
    assert statuses[0].message is not None
    assert statuses[0].simulated is False


def test_official_csv_is_attributed_and_contains_no_vessel_positions() -> None:
    service, _ = _service()
    app = create_app(settings_override=Settings(repository_mode="mock"))
    app.state.official_environmental_service = service

    with TestClient(app) as client:
        response = client.get(f"{API}/report.csv", params={"port_id": "halifax"})

    assert response.status_code == 200
    assert response.headers["x-portsafe-simulated"] == "false"
    assert response.headers["x-portsafe-data-mode"] == "official"
    assert "Test attribution" in response.text
    assert "No vessel positions" in response.text
    assert "trajectory" not in response.text.lower()


def test_provider_status_starts_as_not_checked() -> None:
    service, _ = _service()

    statuses = service.get_provider_statuses()

    assert {status.status for status in statuses} == {"not_checked"}
    assert {status.provider_id for status in statuses} == {
        "eccc",
        "dfo-iwls",
        "aishub",
    }
    assert all(status.simulated is False for status in statuses)


def test_aishub_provider_returns_only_aggregate_counts() -> None:
    now = datetime.now(timezone.utc)
    client = ScriptedJsonClient([
        [
            {"ERROR": False, "RECORDS": 4},
            [
                {"MMSI": "1", "TYPE": "70", "NAVSTAT": "0", "TIME": now.isoformat()},
                {"MMSI": "2", "TYPE": "80", "NAVSTAT": "5", "TIME": now.isoformat()},
                {"MMSI": "3", "TYPE": "60", "NAVSTAT": "0", "TIME": now.isoformat()},
                {"MMSI": "1", "TYPE": "70", "NAVSTAT": "0", "TIME": now.isoformat()},
            ],
        ],
    ])
    data = AISHubAggregateTrafficProvider(
        client,
        api_key="test-only-key",
        enabled=True,
    ).fetch_traffic(PORTS[0])

    assert data.availability == "available"
    assert data.commercial_vessels == 3
    assert data.cargo_vessels == 1
    assert data.tanker_vessels == 1
    assert data.passenger_vessels == 1
    assert data.underway_vessels == 2
    assert data.anchored_or_moored_vessels == 1
    assert data.simulated is False
    assert "MMSI" not in data.model_dump_json()
    assert "positions" in data.note


def test_aggregate_traffic_api_contract_and_attribution() -> None:
    service, _ = _service()
    app = create_app(settings_override=Settings(repository_mode="mock"))
    app.state.official_environmental_service = service

    with TestClient(app) as client:
        response = client.get(f"{API}/traffic/halifax")

    assert response.status_code == 200
    body = response.json()
    assert body["dataMode"] == "official"
    assert body["simulated"] is False
    assert body["data"]["commercialVessels"] == 12
    assert body["data"]["attribution"] == "Data: AISHub contributors"
    assert body["data"]["latestObservationAt"] is not None


def test_unconfigured_or_disabled_traffic_is_explicitly_unavailable() -> None:
    app = create_app(settings_override=Settings(
        repository_mode="mock",
        aishub_enabled=False,
    ))
    with TestClient(app) as client:
        response = client.get(f"{API}/traffic/halifax")

    assert response.status_code == 200
    body = response.json()
    assert body["data"]["availability"] == "unavailable"
    assert "not configured" in (body["data"]["message"] or "").lower()
