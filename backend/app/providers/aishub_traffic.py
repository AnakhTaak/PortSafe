from datetime import datetime, timezone
from urllib.parse import urlencode

from app.models.domain import Port
from app.models.environmental import AggregateTrafficData
from app.providers.environmental import JsonHttpClient
from app.providers.http_client import ProviderUnavailableError

ATTRIBUTION = "Data: AISHub contributors"
SOURCE_URL = "https://www.aishub.net"

PORT_BOUNDS = {
    "halifax": (-63.75, 44.45, -63.35, 44.85),
    "saint-john": (-66.25, 45.05, -65.85, 45.45),
    "vancouver": (-123.40, 49.10, -122.80, 49.50),
}


def _integer(value: object) -> int | None:
    if isinstance(value, bool):
        return None
    if isinstance(value, int):
        return value
    if isinstance(value, str):
        try:
            return int(value)
        except ValueError:
            return None
    return None


def _timestamp(value: object) -> datetime | None:
    if not isinstance(value, str):
        return None
    cleaned = value.strip().removesuffix(" GMT")
    try:
        parsed = datetime.fromisoformat(cleaned)
    except ValueError:
        try:
            parsed = datetime.strptime(cleaned, "%Y-%m-%d %H:%M:%S")
        except ValueError:
            return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


class AISHubAggregateTrafficProvider:
    def __init__(
        self,
        client: JsonHttpClient,
        api_key: str | None,
        enabled: bool = True,
    ) -> None:
        self._client = client
        self._api_key = api_key
        self._enabled = enabled

    def fetch_traffic(self, port: Port) -> AggregateTrafficData:
        retrieved_at = datetime.now(timezone.utc)
        if not self._enabled:
            return self._unavailable(
                port,
                retrieved_at,
                "Licensed current aggregate traffic is disabled and not configured.",
            )
        if not self._api_key:
            return self._unavailable(
                port,
                retrieved_at,
                "AISHub is not configured. Add a member API key to the backend.",
            )
        bounds = PORT_BOUNDS.get(port.id)
        if bounds is None:
            return self._unavailable(
                port,
                retrieved_at,
                "No aggregate traffic area is configured for this port.",
            )

        lon_min, lat_min, lon_max, lat_max = bounds
        query = urlencode({
            "username": self._api_key,
            "format": 1,
            "output": "json",
            "latmin": lat_min,
            "latmax": lat_max,
            "lonmin": lon_min,
            "lonmax": lon_max,
            "interval": 60,
        })
        response = self._client.get_json(
            f"https://data.aishub.net/ws.php?{query}"
        )
        if not isinstance(response, list) or len(response) < 2:
            raise ProviderUnavailableError("AISHub returned an invalid aggregate response.")
        header = response[0]
        vessels = response[1]
        if isinstance(header, dict) and header.get("ERROR"):
            raise ProviderUnavailableError(
                str(header.get("ERROR_MESSAGE") or "AISHub rejected the request.")
            )
        if not isinstance(vessels, list):
            raise ProviderUnavailableError("AISHub returned no vessel records.")

        unique: dict[str, dict[str, object]] = {}
        latest_observation_at: datetime | None = None
        for item in vessels:
            if not isinstance(item, dict):
                continue
            mmsi = str(item.get("MMSI") or "")
            if not mmsi:
                continue
            unique[mmsi] = item
            observed_at = _timestamp(item.get("TIME"))
            if observed_at is not None and (
                latest_observation_at is None
                or observed_at > latest_observation_at
            ):
                latest_observation_at = observed_at

        counts = {
            "cargo": 0,
            "tanker": 0,
            "passenger": 0,
            "other": 0,
            "underway": 0,
            "anchored_or_moored": 0,
        }
        for item in unique.values():
            ship_type = _integer(item.get("TYPE"))
            navigation_status = _integer(item.get("NAVSTAT"))
            if ship_type is None:
                continue
            if 70 <= ship_type <= 79:
                counts["cargo"] += 1
            elif 80 <= ship_type <= 89:
                counts["tanker"] += 1
            elif 60 <= ship_type <= 69:
                counts["passenger"] += 1
            elif 50 <= ship_type <= 59 or 20 <= ship_type <= 29 or 30 <= ship_type <= 39:
                counts["other"] += 1
            else:
                continue

            if navigation_status in {0, 2, 3, 4, 8, 9, 11, 12, 13, 14, 15}:
                counts["underway"] += 1
            if navigation_status in {1, 5, 6, 7}:
                counts["anchored_or_moored"] += 1

        commercial = (
            counts["cargo"]
            + counts["tanker"]
            + counts["passenger"]
            + counts["other"]
        )
        return AggregateTrafficData(
            port_id=port.id,
            availability="available",
            retrieved_at=retrieved_at,
            latest_observation_at=latest_observation_at,
            commercial_vessels=commercial,
            cargo_vessels=counts["cargo"],
            tanker_vessels=counts["tanker"],
            passenger_vessels=counts["passenger"],
            other_commercial_vessels=counts["other"],
            underway_vessels=counts["underway"],
            anchored_or_moored_vessels=counts["anchored_or_moored"],
            congestion_indicator=None,
            attribution=ATTRIBUTION,
            source_url=SOURCE_URL,
            note=(
                "Aggregate count of AISHub commercial AIS reports in the configured "
                "port area. Individual vessel identities and positions are discarded."
            ),
        )

    @staticmethod
    def _unavailable(
        port: Port,
        retrieved_at: datetime,
        message: str,
    ) -> AggregateTrafficData:
        return AggregateTrafficData(
            port_id=port.id,
            availability="unavailable",
            retrieved_at=retrieved_at,
            message=message,
            attribution=ATTRIBUTION,
            source_url=SOURCE_URL,
            note=(
                "No aggregate commercial traffic is displayed unless an authorized "
                "AISHub contributor API key is configured."
            ),
        )
