import csv
from datetime import datetime, timezone
from io import StringIO
from typing import Annotated

from fastapi import APIRouter, Depends, Path, Query
from fastapi.responses import Response

from app.core.dependencies import (
    get_official_environmental_service,
    get_port_service,
)
from app.models.environmental import (
    AggregateTrafficData,
    OfficialDataEnvelope,
    OfficialProviderStatus,
    OfficialTideData,
    OfficialWeatherData,
)
from app.services.environmental_service import OfficialEnvironmentalService
from app.services.port_service import PortService

router = APIRouter(prefix="/environmental", tags=["official environmental data"])
PortPath = Annotated[
    str,
    Path(
        min_length=1,
        max_length=64,
        pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
    ),
]


@router.get(
    "/weather/{port_id}",
    response_model=OfficialDataEnvelope[OfficialWeatherData],
)
def get_port_weather(
    port_id: PortPath,
    service: Annotated[
        OfficialEnvironmentalService,
        Depends(get_official_environmental_service),
    ],
    ports: Annotated[PortService, Depends(get_port_service)],
) -> OfficialDataEnvelope[OfficialWeatherData]:
    weather, statuses = service.get_weather(ports.get_port(port_id))
    return OfficialDataEnvelope(
        data=weather,
        provider_status=statuses,
        generated_at=datetime.now(timezone.utc),
    )


@router.get(
    "/tides/{port_id}",
    response_model=OfficialDataEnvelope[OfficialTideData],
)
def get_port_tides(
    port_id: PortPath,
    service: Annotated[
        OfficialEnvironmentalService,
        Depends(get_official_environmental_service),
    ],
    ports: Annotated[PortService, Depends(get_port_service)],
    days: Annotated[int, Query(ge=1, le=7)] = 7,
) -> OfficialDataEnvelope[OfficialTideData]:
    tides, statuses = service.get_tides(ports.get_port(port_id), days)
    return OfficialDataEnvelope(
        data=tides,
        provider_status=statuses,
        generated_at=datetime.now(timezone.utc),
    )


@router.get(
    "/providers/status",
    response_model=OfficialDataEnvelope[list[OfficialProviderStatus]],
)
def get_provider_status(
    service: Annotated[
        OfficialEnvironmentalService,
        Depends(get_official_environmental_service),
    ],
) -> OfficialDataEnvelope[list[OfficialProviderStatus]]:
    return OfficialDataEnvelope(
        data=service.get_provider_statuses(),
        generated_at=datetime.now(timezone.utc),
    )


@router.get(
    "/traffic/{port_id}",
    response_model=OfficialDataEnvelope[AggregateTrafficData],
)
def get_current_aggregate_traffic(
    port_id: PortPath,
    service: Annotated[
        OfficialEnvironmentalService,
        Depends(get_official_environmental_service),
    ],
    ports: Annotated[PortService, Depends(get_port_service)],
) -> OfficialDataEnvelope[AggregateTrafficData]:
    traffic, statuses = service.get_traffic(ports.get_port(port_id))
    return OfficialDataEnvelope(
        data=traffic,
        provider_status=statuses,
        generated_at=datetime.now(timezone.utc),
    )


def _official_csv(
    weather: OfficialWeatherData,
    tides: OfficialTideData,
    generated_at: datetime,
) -> str:
    output = StringIO(newline="")
    writer = csv.writer(output)
    writer.writerow(["PortSafe official environmental data report"])
    writer.writerow(["Data mode", "Official public sources"])
    writer.writerow(["Simulated", "No"])
    writer.writerow(["Port ID", weather.port_id])
    writer.writerow(["Generated at (UTC)", generated_at.isoformat()])
    writer.writerow(["ECCC source", weather.source_url])
    writer.writerow(["DFO source", tides.source_url])
    writer.writerow(["ECCC attribution", weather.attribution])
    writer.writerow(["DFO attribution", tides.attribution])
    writer.writerow([])
    writer.writerow(["Weather field", "Value", "Unit", "Source timestamp"])
    if weather.current:
        writer.writerow(
            [
                "Observation station",
                weather.current.station_name,
                "",
                weather.current.observed_at.isoformat(),
            ]
        )
        for label, value, unit in (
            ("Temperature", weather.current.temperature_c, "C"),
            ("Wind speed", weather.current.wind_speed_kmh, "km/h"),
            ("Wind direction", weather.current.wind_direction, ""),
            ("Wind gust", weather.current.wind_gust_kmh, "km/h"),
            ("Pressure", weather.current.pressure_kpa, "kPa"),
            ("Humidity", weather.current.humidity_percent, "%"),
        ):
            writer.writerow(
                [
                    label,
                    "" if value is None else value,
                    unit,
                    weather.current.observed_at.isoformat(),
                ]
            )
    if weather.marine:
        writer.writerow(
            ["Marine area", weather.marine.area_name, "", weather.marine.issued_at or ""]
        )
        writer.writerow(
            [
                "Marine wave summary",
                weather.marine.wave_summary or "",
                "",
                weather.marine.wave_issued_at or "",
            ]
        )
        for warning in weather.marine.warnings:
            writer.writerow(
                [
                    "Marine warning",
                    f"{warning.area_name}: {warning.name} — {warning.status}",
                    "",
                    weather.marine.issued_at or "",
                ]
            )
    writer.writerow([])
    writer.writerow(
        ["Water level series", "Timestamp (UTC)", "Level (m)", "QC flag", "Reviewed"]
    )
    for series_name, points in (
        ("Observed", tides.observations),
        ("Predicted", tides.predictions),
        ("High/low prediction", tides.high_low_predictions),
    ):
        for point in points:
            writer.writerow(
                [
                    series_name,
                    point.event_at.isoformat(),
                    point.value_metres,
                    point.quality_flag or "",
                    "" if point.reviewed is None else point.reviewed,
                ]
            )
    writer.writerow([])
    writer.writerow(["This report contains environmental data only."])
    writer.writerow(["No vessel positions, trajectories, or simulated statistics are included."])
    return output.getvalue()


@router.get("/report.csv", response_class=Response)
def export_official_report(
    service: Annotated[
        OfficialEnvironmentalService,
        Depends(get_official_environmental_service),
    ],
    ports: Annotated[PortService, Depends(get_port_service)],
    port_id: Annotated[
        str,
        Query(
            min_length=1,
            max_length=64,
            pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$",
        ),
    ] = "halifax",
    days: Annotated[int, Query(ge=1, le=7)] = 7,
) -> Response:
    port = ports.get_port(port_id)
    weather, _ = service.get_weather(port)
    tides, _ = service.get_tides(port, days)
    generated_at = datetime.now(timezone.utc)
    filename = f"portsafe-official-environmental-{port_id}-{days}d.csv"
    return Response(
        content=_official_csv(weather, tides, generated_at),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-PortSafe-Simulated": "false",
            "X-PortSafe-Data-Mode": "official",
        },
    )
