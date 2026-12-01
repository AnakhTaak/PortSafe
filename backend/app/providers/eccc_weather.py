from datetime import datetime, timezone
import math
from urllib.parse import urlencode

from app.models.domain import Port
from app.models.environmental import (
    CurrentWeather,
    DataAvailability,
    MarineForecast,
    MarineWarning,
    MarineWindForecast,
    OfficialWeatherData,
    WeatherForecastPeriod,
)
from app.providers.environmental import JsonHttpClient
from app.providers.http_client import ProviderUnavailableError

ECCC_ROOT = "https://api.weather.gc.ca"
ECCC_CATALOG = "https://api.weather.gc.ca"
MARINE_FORECAST_IDS = {
    "halifax": "m0000053",
    "saint-john": "m0000034",
    "vancouver": "m0000028",
}
ATTRIBUTION = "Weather data provided by Environment and Climate Change Canada."


def _english(value: object) -> object:
    if isinstance(value, dict):
        return value.get("en")
    return value


def _number(value: object) -> float | None:
    raw = _english(value)
    if isinstance(raw, bool) or not isinstance(raw, (int, float)):
        return None
    result = float(raw)
    return result if math.isfinite(result) else None


def _text(value: object) -> str | None:
    raw = _english(value)
    return raw.strip() if isinstance(raw, str) and raw.strip() else None


def _timestamp(value: object) -> datetime | None:
    raw = _english(value)
    if not isinstance(raw, str):
        return None
    try:
        parsed = datetime.fromisoformat(raw.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _distance_km(first: tuple[float, float], second: tuple[float, float]) -> float:
    longitude_one, latitude_one = map(math.radians, first)
    longitude_two, latitude_two = map(math.radians, second)
    latitude_delta = latitude_two - latitude_one
    longitude_delta = longitude_two - longitude_one
    haversine = (
        math.sin(latitude_delta / 2) ** 2
        + math.cos(latitude_one)
        * math.cos(latitude_two)
        * math.sin(longitude_delta / 2) ** 2
    )
    return 6371.0 * 2 * math.atan2(math.sqrt(haversine), math.sqrt(1 - haversine))


def _forecast_period(raw: object) -> WeatherForecastPeriod | None:
    if not isinstance(raw, dict):
        return None
    period = raw.get("period")
    temperatures = raw.get("temperatures")
    temperature_values = (
        temperatures.get("temperature", [])
        if isinstance(temperatures, dict)
        else []
    )
    high: float | None = None
    low: float | None = None
    if isinstance(temperature_values, list):
        for item in temperature_values:
            if not isinstance(item, dict):
                continue
            temperature_class = _text(item.get("class"))
            value = _number(item.get("value"))
            if temperature_class == "high":
                high = value
            elif temperature_class == "low":
                low = value

    winds = raw.get("winds")
    wind_periods = winds.get("periods", []) if isinstance(winds, dict) else []
    wind: str | None = None
    if isinstance(wind_periods, list) and wind_periods:
        first_wind = wind_periods[0]
        if isinstance(first_wind, dict):
            direction = _text(first_wind.get("direction"))
            speed = _number(first_wind.get("speed"))
            if direction and speed is not None:
                wind = f"{direction}, {speed:g} km/h"
            elif direction:
                wind = direction

    period_name = (
        _text(period.get("textForecastName"))
        if isinstance(period, dict)
        else None
    )
    summary = _text(raw.get("textSummary"))
    precipitation = raw.get("precipitation")
    precipitation_summary = (
        _text(precipitation.get("textSummary"))
        if isinstance(precipitation, dict)
        else None
    )
    if not period_name:
        return None
    return WeatherForecastPeriod(
        period=period_name,
        summary=summary,
        temperature_high_c=high,
        temperature_low_c=low,
        wind=wind,
        precipitation=precipitation_summary,
    )


class ECCCWeatherProvider:
    def __init__(self, client: JsonHttpClient) -> None:
        self._client = client

    def fetch_weather(self, port: Port) -> OfficialWeatherData:
        retrieved_at = datetime.now(timezone.utc)
        errors: list[str] = []
        current: CurrentWeather | None = None
        forecast: list[WeatherForecastPeriod] = []
        marine: MarineForecast | None = None
        latest_observation_at: datetime | None = None

        try:
            feature = self._nearest_city_feature(port)
            current, forecast = self._normalize_city_feature(feature, port)
            latest_observation_at = current.observed_at if current else None
        except ProviderUnavailableError:
            errors.append("current_weather")

        try:
            marine = self._normalize_marine_feature(port)
        except ProviderUnavailableError:
            errors.append("marine_forecast")

        availability: DataAvailability
        if current is None and not forecast and marine is None:
            availability = "unavailable"
        elif errors:
            availability = "partial"
        else:
            availability = "available"

        message = None
        if errors and availability == "partial":
            message = (
                "Some ECCC fields are unavailable. Available observations and "
                "forecasts remain attributed to their source."
            )
        elif availability == "unavailable":
            message = "ECCC weather and marine forecast data are currently unavailable."

        return OfficialWeatherData(
            port_id=port.id,
            availability=availability,
            retrieved_at=retrieved_at,
            latest_observation_at=latest_observation_at,
            current=current,
            forecast=forecast,
            marine=marine,
            message=message,
            attribution=ATTRIBUTION,
            source_url=ECCC_CATALOG,
        )

    def _nearest_city_feature(self, port: Port) -> dict[str, object]:
        longitude, latitude = port.position
        bbox = (
            f"{longitude - 0.8},{latitude - 0.65},"
            f"{longitude + 0.8},{latitude + 0.65}"
        )
        query = urlencode(
            {
                "f": "json",
                "limit": 50,
                "bbox": bbox,
                "sortby": "-lastUpdated",
            }
        )
        response = self._client.get_json(
            f"{ECCC_ROOT}/collections/citypageweather-realtime/items?{query}"
        )
        if not isinstance(response, dict):
            raise ProviderUnavailableError("ECCC returned an invalid weather response.")
        features = response.get("features")
        if not isinstance(features, list):
            raise ProviderUnavailableError("ECCC returned no weather stations.")

        candidates: list[tuple[float, dict[str, object]]] = []
        for feature in features:
            if not isinstance(feature, dict):
                continue
            geometry = feature.get("geometry")
            properties = feature.get("properties")
            if not isinstance(geometry, dict) or not isinstance(properties, dict):
                continue
            coordinates = geometry.get("coordinates")
            if (
                geometry.get("type") != "Point"
                or not isinstance(coordinates, list)
                or len(coordinates) < 2
                or not all(isinstance(value, (int, float)) for value in coordinates[:2])
            ):
                continue
            conditions = properties.get("currentConditions")
            if not isinstance(conditions, dict):
                continue
            observed_at = _timestamp(conditions.get("timestamp"))
            if observed_at is None:
                continue
            distance = _distance_km(
                port.position,
                (float(coordinates[0]), float(coordinates[1])),
            )
            candidates.append((distance, feature))
        if not candidates:
            raise ProviderUnavailableError("ECCC returned no usable local observations.")
        return min(candidates, key=lambda item: item[0])[1]

    @staticmethod
    def _normalize_city_feature(
        feature: dict[str, object],
        port: Port,
    ) -> tuple[CurrentWeather | None, list[WeatherForecastPeriod]]:
        properties = feature.get("properties")
        if not isinstance(properties, dict):
            return None, []
        conditions = properties.get("currentConditions")
        if not isinstance(conditions, dict):
            return None, []
        station = conditions.get("station")
        station_name = (
            _text(station.get("value"))
            if isinstance(station, dict)
            else None
        ) or _text(properties.get("name")) or "Nearby ECCC station"
        geometry = feature.get("geometry")
        coordinates = (
            geometry.get("coordinates")
            if isinstance(geometry, dict)
            else None
        )
        distance = None
        if (
            isinstance(coordinates, list)
            and len(coordinates) >= 2
            and all(isinstance(value, (int, float)) for value in coordinates[:2])
        ):
            distance = _distance_km(
                port.position,
                (float(coordinates[0]), float(coordinates[1])),
            )
        observed_at = _timestamp(conditions.get("timestamp"))
        current = None
        if observed_at is not None:
            wind = conditions.get("wind")
            wind = wind if isinstance(wind, dict) else {}
            wind_speed = wind.get("speed")
            wind_direction = wind.get("direction")
            wind_bearing = wind.get("bearing")
            wind_gust = wind.get("gust")
            pressure = conditions.get("pressure")
            temperature = conditions.get("temperature")
            humidity = conditions.get("relativeHumidity")
            current = CurrentWeather(
                station_name=station_name,
                station_code=(
                    _text(station.get("code")) if isinstance(station, dict) else None
                ),
                distance_km=distance,
                observed_at=observed_at,
                condition=_text(conditions.get("condition")),
                temperature_c=_number(temperature.get("value"))
                if isinstance(temperature, dict)
                else None,
                wind_speed_kmh=_number(wind_speed.get("value"))
                if isinstance(wind_speed, dict)
                else None,
                wind_direction=_text(wind_direction.get("value"))
                if isinstance(wind_direction, dict)
                else None,
                wind_bearing_degrees=_number(wind_bearing.get("value"))
                if isinstance(wind_bearing, dict)
                else None,
                wind_gust_kmh=_number(wind_gust.get("value"))
                if isinstance(wind_gust, dict)
                else None,
                pressure_kpa=_number(pressure.get("value"))
                if isinstance(pressure, dict)
                else None,
                humidity_percent=_number(humidity.get("value"))
                if isinstance(humidity, dict)
                else None,
            )

        forecast_group = properties.get("forecastGroup")
        raw_periods = (
            forecast_group.get("forecasts", [])
            if isinstance(forecast_group, dict)
            else []
        )
        forecast = (
            [
                period
                for item in raw_periods
                if (period := _forecast_period(item)) is not None
            ]
            if isinstance(raw_periods, list)
            else []
        )
        return current, forecast

    def _normalize_marine_feature(self, port: Port) -> MarineForecast:
        feature_id = MARINE_FORECAST_IDS.get(port.id)
        if feature_id is None:
            raise ProviderUnavailableError(
                "No ECCC marine forecast area is configured for this port."
            )
        response = self._client.get_json(
            f"{ECCC_ROOT}/collections/marineweather-realtime/items/"
            f"{feature_id}?f=json"
        )
        if not isinstance(response, dict):
            raise ProviderUnavailableError("ECCC returned an invalid marine forecast.")
        properties = response.get("properties")
        if not isinstance(properties, dict):
            raise ProviderUnavailableError("ECCC returned no marine forecast details.")
        area = properties.get("area")
        area_value = area.get("value") if isinstance(area, dict) else None
        area_name = _text(area_value) or port.name

        regular_forecast = properties.get("regularForecast")
        regular_forecast = (
            regular_forecast if isinstance(regular_forecast, dict) else {}
        )
        raw_wind_locations = regular_forecast.get("locations", [])
        wind: list[MarineWindForecast] = []
        if isinstance(raw_wind_locations, list):
            for location in raw_wind_locations:
                if not isinstance(location, dict):
                    continue
                condition = location.get("weatherCondition")
                condition = condition if isinstance(condition, dict) else {}
                wind_forecast = _text(condition.get("wind"))
                if wind_forecast:
                    wind.append(
                        MarineWindForecast(
                            area_name=_text(location.get("name")) or area_name,
                            period=_text(condition.get("periodOfCoverage")),
                            forecast=wind_forecast,
                        )
                    )

        wave_forecast = properties.get("waveForecast")
        wave_forecast = wave_forecast if isinstance(wave_forecast, dict) else {}
        wave_locations = wave_forecast.get("locations", [])
        wave_summaries: list[str] = []
        if isinstance(wave_locations, list):
            for location in wave_locations:
                if not isinstance(location, dict):
                    continue
                condition = location.get("weatherCondition")
                condition = condition if isinstance(condition, dict) else {}
                summary = _text(condition.get("textSummary"))
                if summary:
                    name = _text(location.get("name"))
                    wave_summaries.append(
                        f"{name}: {summary}" if name else summary
                    )

        raw_warnings = properties.get("warnings")
        warning_locations = (
            raw_warnings.get("locations", [])
            if isinstance(raw_warnings, dict)
            else []
        )
        warnings: list[MarineWarning] = []
        if isinstance(warning_locations, list):
            for location in warning_locations:
                if not isinstance(location, dict):
                    continue
                raw_events = location.get("events", [])
                if not isinstance(raw_events, list):
                    continue
                for event in raw_events:
                    if not isinstance(event, dict):
                        continue
                    name = _text(event.get("name"))
                    status = _text(event.get("status"))
                    if name and status:
                        warnings.append(
                            MarineWarning(
                                area_name=_text(location.get("name")) or area_name,
                                name=name,
                                status=status,
                            )
                        )

        return MarineForecast(
            area_name=area_name,
            issued_at=_timestamp(regular_forecast.get("issuedDatetimeUTC")),
            wind=wind,
            wave_summary=" ".join(wave_summaries) or None,
            wave_issued_at=_timestamp(wave_forecast.get("issuedDatetimeUTC")),
            warnings=warnings,
        )
