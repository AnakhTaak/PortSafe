import csv
from collections.abc import Callable
from datetime import date
from io import StringIO
from typing import Annotated, TypeVar

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import Response

from app.core.dependencies import get_analytics_service, get_port_service
from app.models.analytics import (
    AggregateReport,
    AnalyticsActivity,
    AnalyticsCongestion,
    AnalyticsOverview,
    AnalyticsTurnaround,
    VesselTypeDistribution,
)
from app.models.responses import DataResponse
from app.services.analytics_service import (
    AnalyticsService,
    InvalidAnalyticsPeriodError,
)
from app.services.port_service import PortService

router = APIRouter(prefix="/analytics", tags=["analytics"])
Result = TypeVar("Result")


def _validate_port(port_service: PortService, port_id: str) -> None:
    port_service.get_port(port_id)


def _csv_content(report: AggregateReport) -> str:
    output = StringIO(newline="")
    writer = csv.writer(output)
    overview = report.overview
    writer.writerow(["PortSafe simulated aggregate report"])
    writer.writerow(["Simulated data", "Yes"])
    writer.writerow(["Data source", overview.data_source])
    writer.writerow(["Port ID", overview.port_id])
    writer.writerow(["Period start (UTC)", overview.start_date.isoformat()])
    writer.writerow(["Period end (UTC)", overview.end_date.isoformat()])
    writer.writerow(["Generated at (UTC)", overview.generated_at.isoformat()])
    writer.writerow([])
    writer.writerow(
        ["Metric", "Value", "Unit", "Sufficient data", "Sample count", "Note"]
    )
    for label, metric in (
        ("Vessels observed", overview.vessels_observed),
        ("Position observations", overview.position_observations),
        ("Arrivals", overview.arrivals),
        ("Departures", overview.departures),
        ("Average turnaround", overview.average_turnaround_hours),
        ("Congestion index", overview.congestion_index),
    ):
        writer.writerow(
            [
                label,
                metric.value if metric.value is not None else "",
                metric.unit,
                metric.sufficient_data,
                metric.sample_count,
                metric.note or "",
            ]
        )
    writer.writerow([])
    writer.writerow(
        [
            "Date (UTC)",
            "Vessels observed",
            "Position observations",
            "Arrivals",
            "Departures",
            "Active vessels snapshot",
            "Average turnaround hours snapshot",
        ]
    )
    for point in report.activity.points:
        writer.writerow(
            [
                point.date.isoformat(),
                point.vessels_observed if point.vessels_observed is not None else "",
                (
                    point.position_observations
                    if point.position_observations is not None
                    else ""
                ),
                point.arrivals if point.arrivals is not None else "",
                point.departures if point.departures is not None else "",
                point.active_vessels if point.active_vessels is not None else "",
                (
                    point.average_turnaround_hours
                    if point.average_turnaround_hours is not None
                    else ""
                ),
            ]
        )
    writer.writerow([])
    writer.writerow(["Vessel type", "Unique vessels observed", "Share percent"])
    for item in report.vessel_types.items:
        writer.writerow([item.vessel_type, item.vessel_count, item.share_percent])
    writer.writerow(
        ["No individual vessel trajectories are included in this report."]
    )
    return output.getvalue()


def _run(
    service: AnalyticsService,
    port_service: PortService,
    port_id: str,
    start_date: date | None,
    end_date: date | None,
    operation: Callable[[str, date | None, date | None], Result],
) -> Result:
    _validate_port(port_service, port_id)
    try:
        return operation(port_id, start_date, end_date)
    except InvalidAnalyticsPeriodError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error


@router.get("/overview", response_model=DataResponse[AnalyticsOverview])
def analytics_overview(
    service: Annotated[AnalyticsService, Depends(get_analytics_service)],
    ports: Annotated[PortService, Depends(get_port_service)],
    port_id: Annotated[
        str, Query(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    ] = "halifax",
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
) -> DataResponse[AnalyticsOverview]:
    return DataResponse(
        data=_run(
            service, ports, port_id, start_date, end_date, service.overview
        )
    )


@router.get("/activity", response_model=DataResponse[AnalyticsActivity])
def analytics_activity(
    service: Annotated[AnalyticsService, Depends(get_analytics_service)],
    ports: Annotated[PortService, Depends(get_port_service)],
    port_id: Annotated[
        str, Query(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    ] = "halifax",
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
) -> DataResponse[AnalyticsActivity]:
    return DataResponse(
        data=_run(service, ports, port_id, start_date, end_date, service.activity)
    )


@router.get("/vessel-types", response_model=DataResponse[VesselTypeDistribution])
def analytics_vessel_types(
    service: Annotated[AnalyticsService, Depends(get_analytics_service)],
    ports: Annotated[PortService, Depends(get_port_service)],
    port_id: Annotated[
        str, Query(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    ] = "halifax",
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
) -> DataResponse[VesselTypeDistribution]:
    return DataResponse(
        data=_run(
            service, ports, port_id, start_date, end_date, service.vessel_types
        )
    )


@router.get("/turnaround", response_model=DataResponse[AnalyticsTurnaround])
def analytics_turnaround(
    service: Annotated[AnalyticsService, Depends(get_analytics_service)],
    ports: Annotated[PortService, Depends(get_port_service)],
    port_id: Annotated[
        str, Query(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    ] = "halifax",
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
) -> DataResponse[AnalyticsTurnaround]:
    return DataResponse(
        data=_run(
            service, ports, port_id, start_date, end_date, service.turnaround
        )
    )


@router.get("/congestion", response_model=DataResponse[AnalyticsCongestion])
def analytics_congestion(
    service: Annotated[AnalyticsService, Depends(get_analytics_service)],
    ports: Annotated[PortService, Depends(get_port_service)],
    port_id: Annotated[
        str, Query(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    ] = "halifax",
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
) -> DataResponse[AnalyticsCongestion]:
    return DataResponse(
        data=_run(
            service, ports, port_id, start_date, end_date, service.congestion
        )
    )


@router.get("/report", response_model=DataResponse[AggregateReport])
def analytics_report(
    service: Annotated[AnalyticsService, Depends(get_analytics_service)],
    ports: Annotated[PortService, Depends(get_port_service)],
    port_id: Annotated[
        str, Query(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    ] = "halifax",
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
) -> DataResponse[AggregateReport]:
    return DataResponse(
        data=_run(service, ports, port_id, start_date, end_date, service.report)
    )


@router.get("/report.csv", response_class=Response)
def export_analytics_report(
    service: Annotated[AnalyticsService, Depends(get_analytics_service)],
    ports: Annotated[PortService, Depends(get_port_service)],
    port_id: Annotated[
        str, Query(min_length=1, max_length=64, pattern=r"^[a-z0-9]+(?:-[a-z0-9]+)*$")
    ] = "halifax",
    start_date: Annotated[date | None, Query()] = None,
    end_date: Annotated[date | None, Query()] = None,
) -> Response:
    report = _run(service, ports, port_id, start_date, end_date, service.report)
    filename = (
        f"portsafe-simulated-{port_id}-{report.overview.start_date}-"
        f"{report.overview.end_date}.csv"
    )
    return Response(
        content=_csv_content(report),
        media_type="text/csv; charset=utf-8",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "X-PortSafe-Simulated": "true",
        },
    )
