from datetime import datetime, timedelta, timezone
import math
from urllib.parse import urlencode

from app.models.domain import Port
from app.models.environmental import (
    DataAvailability,
    OfficialTideData,
    WaterLevelPoint,
)
from app.providers.environmental import JsonHttpClient
from app.providers.http_client import ProviderUnavailableError

DFO_API = "https://api-iwls.dfo-mpo.gc.ca/api/v1"
DFO_OPENAPI = "https://api-iwls.dfo-mpo.gc.ca/v3/api-docs/v1"
ATTRIBUTION = "Water-level observations and predictions provided by Fisheries and Oceans Canada."
STATIONS = {
    "halifax": (
        "5cebf1df3d0f4a073c4bbcbb",
        "00490",
        "Halifax",
    ),
    "saint-john": (
        "5cebf1df3d0f4a073c4bbc24",
        "00065",
        "Saint John",
    ),
    "vancouver": (
        "5cebf1de3d0f4a073c4bb943",
        "07735",
        "Vancouver",
    ),
}


def _parse_points(response: object) -> list[WaterLevelPoint]:
    if not isinstance(response, list):
        raise ProviderUnavailableError("DFO returned an invalid water-level response.")
    points: list[WaterLevelPoint] = []
    for item in response:
        if not isinstance(item, dict):
            continue
        event_date = item.get("eventDate")
        value = item.get("value")
        if not isinstance(event_date, str):
            continue
        if isinstance(value, bool) or not isinstance(value, (int, float)):
            continue
        if not math.isfinite(float(value)):
            continue
        try:
            event_at = datetime.fromisoformat(event_date.replace("Z", "+00:00"))
        except ValueError:
            continue
        if event_at.tzinfo is None:
            event_at = event_at.replace(tzinfo=timezone.utc)
        points.append(
            WaterLevelPoint(
                event_at=event_at.astimezone(timezone.utc),
                value_metres=float(value),
                quality_flag=(
                    item.get("qcFlagCode")
                    if isinstance(item.get("qcFlagCode"), str)
                    else None
                ),
                reviewed=(
                    item.get("reviewed")
                    if isinstance(item.get("reviewed"), bool)
                    else None
                ),
            )
        )
    return sorted(points, key=lambda point: point.event_at)


class DFOTidesProvider:
    def __init__(self, client: JsonHttpClient) -> None:
        self._client = client

    def fetch_tides(self, port: Port, days: int) -> OfficialTideData:
        if days < 1 or days > 7:
            raise ValueError("Tide history range must be between 1 and 7 days.")
        station = STATIONS.get(port.id)
        if station is None:
            raise ProviderUnavailableError(
                "No DFO water-level station is configured for this port."
            )

        station_id, station_code, station_name = station
        retrieved_at = datetime.now(timezone.utc)
        start = retrieved_at - timedelta(days=days)
        end = retrieved_at + timedelta(days=days)
        series: dict[str, list[WaterLevelPoint]] = {}
        errors: list[str] = []
        for code, from_date, to_date, resolution in (
            ("wlo", start, retrieved_at, "SIXTY_MINUTES"),
            ("wlp", retrieved_at, end, "SIXTY_MINUTES"),
            ("wlp-hilo", retrieved_at, end, None),
        ):
            query: dict[str, str] = {
                "time-series-code": code,
                "from": from_date.isoformat().replace("+00:00", "Z"),
                "to": to_date.isoformat().replace("+00:00", "Z"),
            }
            if resolution:
                query["resolution"] = resolution
            url = (
                f"{DFO_API}/stations/{station_id}/data?"
                f"{urlencode(query)}"
            )
            try:
                series[code] = _parse_points(self._client.get_json(url))
            except ProviderUnavailableError:
                errors.append(code)

        observations = series.get("wlo", [])
        predictions = series.get("wlp", [])
        high_low = series.get("wlp-hilo", [])
        latest_observation_at = (
            observations[-1].event_at if observations else None
        )
        if not observations and not predictions and not high_low:
            availability: DataAvailability = "unavailable"
        elif errors or not observations:
            availability = "partial"
        else:
            availability = "available"

        message = None
        if errors and availability != "unavailable":
            message = (
                "Some DFO water-level series are unavailable; displayed series "
                "remain identified by observation or prediction type."
            )
        elif availability == "partial":
            message = "DFO returned predictions but no observations for this range."
        elif availability == "unavailable":
            message = "DFO water-level records are currently unavailable."

        return OfficialTideData(
            port_id=port.id,
            availability=availability,
            station_name=station_name,
            station_code=station_code,
            station_id=station_id,
            range_days=days,
            retrieved_at=retrieved_at,
            latest_observation_at=latest_observation_at,
            observations=observations,
            predictions=predictions,
            high_low_predictions=high_low,
            message=message,
            attribution=ATTRIBUTION,
            source_url=DFO_OPENAPI,
        )
