from datetime import datetime, timedelta, timezone
import logging
from collections.abc import Callable
from typing import TypeVar

from pydantic import BaseModel

from app.models.domain import Port
from app.models.environmental import (
    AggregateTrafficData,
    OfficialProviderStatus,
    OfficialTideData,
    OfficialWeatherData,
)
from app.providers.aishub_traffic import ATTRIBUTION as AISHUB_ATTRIBUTION
from app.providers.aishub_traffic import SOURCE_URL as AISHUB_SOURCE_URL
from app.providers.dfo_tides import ATTRIBUTION as DFO_ATTRIBUTION
from app.providers.dfo_tides import DFO_OPENAPI
from app.providers.eccc_weather import ATTRIBUTION as ECCC_ATTRIBUTION
from app.providers.eccc_weather import ECCC_CATALOG
from app.providers.environmental import (
    AggregateTrafficProvider,
    Snapshot,
    WaterLevelProvider,
    WeatherProvider,
)
from app.repositories.environmental import EnvironmentalDataRepository

logger = logging.getLogger(__name__)

WEATHER_PROVIDER = ("eccc", "Environment and Climate Change Canada")
TIDE_PROVIDER = ("dfo-iwls", "Fisheries and Oceans Canada IWLS")
TRAFFIC_PROVIDER = ("aishub", "AISHub contributors")
T = TypeVar("T", bound=BaseModel)


class OfficialEnvironmentalService:
    def __init__(
        self,
        repository: EnvironmentalDataRepository,
        weather_provider: WeatherProvider,
        water_level_provider: WaterLevelProvider,
        cache_seconds: int = 300,
        enabled: bool = True,
        aggregate_traffic_provider: AggregateTrafficProvider | None = None,
        traffic_cache_seconds: int = 60,
    ) -> None:
        self._repository = repository
        self._weather_provider = weather_provider
        self._water_level_provider = water_level_provider
        self._cache_seconds = cache_seconds
        self._enabled = enabled
        self._aggregate_traffic_provider = aggregate_traffic_provider
        self._traffic_cache_seconds = traffic_cache_seconds

    def get_weather(
        self,
        port: Port,
    ) -> tuple[OfficialWeatherData, list[OfficialProviderStatus]]:
        return self._get_data(
            port=port,
            provider_id=WEATHER_PROVIDER[0],
            provider_name=WEATHER_PROVIDER[1],
            dataset_code="weather",
            model=OfficialWeatherData,
            fetch=lambda: self._weather_provider.fetch_weather(port),
            attribution=ECCC_ATTRIBUTION,
            source_url=str(ECCC_CATALOG),
            stale_after=timedelta(hours=6),
            range_days=None,
        )

    def get_tides(
        self,
        port: Port,
        days: int,
    ) -> tuple[OfficialTideData, list[OfficialProviderStatus]]:
        if days < 1 or days > 7:
            raise ValueError("Tide history range must be between 1 and 7 days.")
        return self._get_data(
            port=port,
            provider_id=TIDE_PROVIDER[0],
            provider_name=TIDE_PROVIDER[1],
            dataset_code=f"tides-{days}",
            model=OfficialTideData,
            fetch=lambda: self._water_level_provider.fetch_tides(port, days),
            attribution=DFO_ATTRIBUTION,
            source_url=str(DFO_OPENAPI),
            stale_after=timedelta(hours=6),
            range_days=days,
        )

    def get_provider_statuses(self) -> list[OfficialProviderStatus]:
        existing = {
            str(item["provider_id"]): item
            for item in self._repository.list_provider_statuses()
        }
        return [
            self._status_response(provider_id, name, existing.get(provider_id))
            for provider_id, name in (
                WEATHER_PROVIDER,
                TIDE_PROVIDER,
                TRAFFIC_PROVIDER,
            )
        ]

    def get_traffic(
        self,
        port: Port,
    ) -> tuple[AggregateTrafficData, list[OfficialProviderStatus]]:
        if self._aggregate_traffic_provider is None:
            data = AggregateTrafficData(
                port_id=port.id,
                availability="unavailable",
                retrieved_at=datetime.now(timezone.utc),
                message="Licensed current aggregate traffic is not configured.",
                attribution=AISHUB_ATTRIBUTION,
                source_url=AISHUB_SOURCE_URL,
                note="No individual vessel locations are collected or displayed.",
            )
            status = self._traffic_status(
                "unavailable",
                data,
                "Licensed current aggregate traffic is not configured.",
            )
            return data, [status]

        now = datetime.now(timezone.utc)
        cached = self._repository.get_snapshot(port.id, TRAFFIC_PROVIDER[0], "traffic")
        if cached and now - _as_utc(cached.retrieved_at) <= timedelta(
            seconds=self._traffic_cache_seconds
        ):
            data = AggregateTrafficData.model_validate(cached.payload)
            status = self._traffic_status(
                data.availability,
                data,
                data.message,
            )
            return data, [status]

        try:
            data = self._aggregate_traffic_provider.fetch_traffic(port)
        except (OSError, ValueError, RuntimeError) as error:
            logger.warning(
                "Aggregate traffic provider failed: %s",
                type(error).__name__,
            )
            data = AggregateTrafficData(
                port_id=port.id,
                availability="unavailable",
                retrieved_at=now,
                message="The aggregate traffic provider could not be reached.",
                attribution=AISHUB_ATTRIBUTION,
                source_url=AISHUB_SOURCE_URL,
                note="No individual vessel locations are collected or displayed.",
            )

        if cached and data.availability == "unavailable":
            cached_data = AggregateTrafficData.model_validate(cached.payload)
            stale_data = cached_data.model_copy(
                update={
                    "availability": "stale",
                    "message": (
                        "The provider could not refresh this aggregate. "
                        f"Last retrieved at {_as_utc(cached.retrieved_at).isoformat()}."
                    ),
                }
            )
            status = self._traffic_status("stale", stale_data, stale_data.message)
            return stale_data, [status]

        if data.availability == "available":
            snapshot = Snapshot(
                data.model_dump(mode="json", by_alias=True),
                data.retrieved_at,
                data.latest_observation_at,
            )
            self._repository.save_snapshot(
                port.id,
                TRAFFIC_PROVIDER[0],
                "traffic",
                snapshot,
            )
        status = self._traffic_status(data.availability, data, data.message)
        return data, [status]

    def _traffic_status(
        self,
        state: str,
        data: AggregateTrafficData,
        message: str | None,
    ) -> OfficialProviderStatus:
        now = datetime.now(timezone.utc)
        status = OfficialProviderStatus(
            provider_id=TRAFFIC_PROVIDER[0],
            name=TRAFFIC_PROVIDER[1],
            status=state,
            last_checked_at=now,
            last_success_at=now if state == "available" else None,
            data_updated_at=data.latest_observation_at,
            age_seconds=(
                max(0, int((now - _as_utc(data.latest_observation_at)).total_seconds()))
                if data.latest_observation_at is not None
                else None
            ),
            message=message,
            attribution=AISHUB_ATTRIBUTION,
            source_url=AISHUB_SOURCE_URL,
        )
        self._repository.save_provider_status(self._status_storage(status))
        return status

    def _get_data(
        self,
        *,
        port: Port,
        provider_id: str,
        provider_name: str,
        dataset_code: str,
        model: type[T],
        fetch: Callable[[], T],
        attribution: str,
        source_url: str,
        stale_after: timedelta,
        range_days: int | None,
    ) -> tuple[T, list[OfficialProviderStatus]]:
        now = datetime.now(timezone.utc)
        cached = self._repository.get_snapshot(
            port.id,
            provider_id,
            dataset_code,
        )
        if not self._enabled:
            data = self._unavailable_data(
                model,
                port,
                provider_name,
                attribution,
                source_url,
                "Official data providers are disabled by server configuration.",
                now,
                range_days,
            )
            status = self._save_status(
                provider_id,
                provider_name,
                "unavailable",
                now,
                cached,
                "Official data providers are disabled by server configuration.",
                attribution,
                source_url,
            )
            return data, [status]

        if cached and now - _as_utc(cached.retrieved_at) <= timedelta(
            seconds=self._cache_seconds
        ):
            data = model.model_validate(cached.payload)
            status = self._status_for_data(
                provider_id,
                provider_name,
                data,
                now,
                stale_after,
                attribution,
                source_url,
                cache_age=max(0, int((now - _as_utc(cached.retrieved_at)).total_seconds())),
            )
            if status.status == "stale":
                data = data.model_copy(
                    update={
                        "availability": "stale",
                        "message": (
                            getattr(data, "message", None)
                            or "The latest source timestamp is older than the freshness limit."
                        ),
                    }
                )
            return data, [status]

        try:
            data = fetch()
        except (OSError, ValueError, RuntimeError) as error:
            logger.warning(
                "Official provider %s failed: %s",
                provider_id,
                type(error).__name__,
            )
            data = self._unavailable_data(
                model,
                port,
                provider_name,
                attribution,
                source_url,
                "The official provider could not be reached. Cached data, if present, is marked stale.",
                now,
                range_days,
            )

        data_availability = getattr(data, "availability", "unavailable")
        if data_availability == "unavailable":
            message = (
                getattr(data, "message", None)
                or "The official provider returned no data."
            )
            if cached:
                cached_data = model.model_validate(cached.payload)
                stale_data = cached_data.model_copy(
                    update={
                        "availability": "stale",
                        "message": (
                            "The provider could not refresh this snapshot. "
                            f"Last retrieved at {_as_utc(cached.retrieved_at).isoformat()}."
                        ),
                    }
                )
                previous_status = self._repository.get_provider_status(provider_id)
                previous_success = (
                    previous_status.get("last_success_at")
                    if previous_status
                    else None
                )
                status = self._save_status(
                    provider_id,
                    provider_name,
                    "stale",
                    now,
                    cached,
                    message,
                    attribution,
                    source_url,
                    last_success_at=(
                        previous_success
                        if isinstance(previous_success, datetime)
                        else cached.retrieved_at
                    ),
                )
                return stale_data, [status]
            status = self._save_status(
                provider_id,
                provider_name,
                "unavailable",
                now,
                None,
                message,
                attribution,
                source_url,
            )
            return data, [status]

        retrieved_value = getattr(data, "retrieved_at", now)
        retrieved_at = retrieved_value if isinstance(retrieved_value, datetime) else now
        observed_value = getattr(data, "latest_observation_at", None)
        observed_at = observed_value if isinstance(observed_value, datetime) else None
        payload = data.model_dump(mode="json", by_alias=True)
        snapshot = Snapshot(payload, retrieved_at, observed_at)
        self._repository.save_snapshot(
            port.id,
            provider_id,
            dataset_code,
            snapshot,
        )
        status = self._status_for_data(
            provider_id,
            provider_name,
            data,
            now,
            stale_after,
            attribution,
            source_url,
            cache_age=0,
        )
        self._repository.save_provider_status(
            self._status_storage(status)
        )
        if status.status == "stale":
            data = data.model_copy(
                update={
                    "availability": "stale",
                    "message": (
                        getattr(data, "message", None)
                        or "The latest source timestamp is older than the freshness limit."
                    ),
                }
            )
        return data, [status]

    @staticmethod
    def _unavailable_data(
        model: type[T],
        port: Port,
        provider_name: str,
        attribution: str,
        source_url: str,
        message: str,
        now: datetime,
        range_days: int | None,
    ) -> T:
        fields: dict[str, object] = {
            "port_id": port.id,
            "availability": "unavailable",
            "retrieved_at": now,
            "message": message,
            "attribution": attribution,
            "source_url": source_url,
            "simulated": False,
        }
        if model is OfficialTideData:
            fields.update(
                {
                    "station_name": port.name,
                    "station_code": "unknown",
                    "station_id": "unknown",
                    "range_days": range_days or 1,
                    "units": "m",
                }
            )
        return model.model_validate(fields)

    def _status_for_data(
        self,
        provider_id: str,
        provider_name: str,
        data: BaseModel,
        now: datetime,
        stale_after: timedelta,
        attribution: str,
        source_url: str,
        cache_age: int,
    ) -> OfficialProviderStatus:
        availability = getattr(data, "availability", "unavailable")
        observed_at = getattr(data, "latest_observation_at", None)
        status = availability
        age_seconds = None
        if isinstance(observed_at, datetime):
            age_seconds = max(0, int((now - _as_utc(observed_at)).total_seconds()))
            if now - _as_utc(observed_at) > stale_after:
                status = "stale"
        elif availability == "available":
            age_seconds = cache_age
        previous = self._repository.get_provider_status(provider_id)
        last_success_at = (
            now
            if availability in {"available", "partial"}
            else (
                previous.get("last_success_at")
                if previous
                else None
            )
        )
        message = getattr(data, "message", None)
        if status == "stale" and not message:
            message = "The latest source timestamp is older than the freshness limit."
        result = OfficialProviderStatus(
            provider_id=provider_id,
            name=provider_name,
            status=status,
            last_checked_at=now,
            last_success_at=last_success_at,
            data_updated_at=observed_at,
            age_seconds=age_seconds,
            message=message,
            attribution=attribution,
            source_url=source_url,
        )
        self._repository.save_provider_status(self._status_storage(result))
        return result

    def _save_status(
        self,
        provider_id: str,
        provider_name: str,
        state: str,
        now: datetime,
        cached: Snapshot | None,
        message: str,
        attribution: str,
        source_url: str,
        last_success_at: datetime | None = None,
    ) -> OfficialProviderStatus:
        previous = self._repository.get_provider_status(provider_id)
        successful_at = last_success_at
        if successful_at is None and previous:
            stored_success = previous.get("last_success_at")
            if isinstance(stored_success, datetime):
                successful_at = stored_success
        updated_at = cached.observed_at if cached else None
        age = (
            max(0, int((now - _as_utc(updated_at)).total_seconds()))
            if isinstance(updated_at, datetime)
            else None
        )
        status = OfficialProviderStatus(
            provider_id=provider_id,
            name=provider_name,
            status=state,
            last_checked_at=now,
            last_success_at=successful_at,
            data_updated_at=updated_at,
            age_seconds=age,
            message=message,
            attribution=attribution,
            source_url=source_url,
        )
        self._repository.save_provider_status(self._status_storage(status))
        return status

    def _status_response(
        self,
        provider_id: str,
        name: str,
        stored: dict[str, object] | None,
    ) -> OfficialProviderStatus:
        if provider_id == WEATHER_PROVIDER[0]:
            attribution = ECCC_ATTRIBUTION
            source_url = str(ECCC_CATALOG)
        elif provider_id == TRAFFIC_PROVIDER[0]:
            attribution = AISHUB_ATTRIBUTION
            source_url = AISHUB_SOURCE_URL
        else:
            attribution = DFO_ATTRIBUTION
            source_url = str(DFO_OPENAPI)
        if stored is None:
            return OfficialProviderStatus(
                provider_id=provider_id,
                name=name,
                status="not_checked",
                attribution=attribution,
                source_url=source_url,
            )
        return OfficialProviderStatus.model_validate(stored)

    @staticmethod
    def _status_storage(
        status: OfficialProviderStatus,
    ) -> dict[str, object]:
        return {
            "provider_id": status.provider_id,
            "name": status.name,
            "status": status.status,
            "last_checked_at": status.last_checked_at,
            "last_success_at": status.last_success_at,
            "data_updated_at": status.data_updated_at,
            "message": status.message,
            "attribution": status.attribution,
            "source_url": str(status.source_url),
            "is_simulated": False,
        }


def _as_utc(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value.astimezone(timezone.utc)
