from datetime import date, datetime, timedelta, timezone

from fastapi.testclient import TestClient

from app.core.config import Settings
from app.main import create_app
from app.models.analytics import AnalyticsOverview
from app.repositories.analytics import (
    DailyPortStatistics,
    DailyPositionActivity,
    PositionSummary,
    VesselTypeActivity,
)
from app.services.analytics_service import (
    AnalyticsService,
    InvalidAnalyticsPeriodError,
    normalize_period,
)

API = "/api/v1/analytics"


class FixtureAnalyticsRepository:
    def __init__(self) -> None:
        today = datetime.now(timezone.utc).date()
        self.positions = [
            DailyPositionActivity(today - timedelta(days=2), 8, 4),
            DailyPositionActivity(today - timedelta(days=1), 10, 5),
            DailyPositionActivity(today, 12, 6),
            DailyPositionActivity(today - timedelta(days=5), 4, 2),
            DailyPositionActivity(today - timedelta(days=4), 6, 3),
            DailyPositionActivity(today - timedelta(days=3), 8, 4),
        ]
        self.statistics = [
            DailyPortStatistics(today - timedelta(days=2), 10, 2, 1, 28.0),
            DailyPortStatistics(today - timedelta(days=1), 20, 3, 2, 30.0),
            DailyPortStatistics(today, 15, 1, 1, 32.0),
            DailyPortStatistics(today - timedelta(days=5), 8, 1, 1, 24.0),
            DailyPortStatistics(today - timedelta(days=4), 10, 2, 1, 26.0),
            DailyPortStatistics(today - timedelta(days=3), 12, 1, 0, 28.0),
        ]

    def get_position_summary(
        self,
        _port_id: str,
        start_date: date,
        end_date: date,
    ) -> PositionSummary:
        rows = [
            row for row in self.positions if start_date <= row.day <= end_date
        ]
        return PositionSummary(
            observation_count=sum(row.observation_count for row in rows),
            vessel_count=max((row.vessel_count for row in rows), default=0),
        )

    def get_daily_position_activity(
        self,
        _port_id: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPositionActivity]:
        return [
            row for row in self.positions if start_date <= row.day <= end_date
        ]

    def get_daily_port_statistics(
        self,
        _port_id: str,
        start_date: date,
        end_date: date,
    ) -> list[DailyPortStatistics]:
        return [
            row for row in self.statistics if start_date <= row.day <= end_date
        ]

    def get_vessel_type_activity(
        self,
        _port_id: str,
        start_date: date,
        end_date: date,
    ) -> list[VesselTypeActivity]:
        if start_date <= datetime.now(timezone.utc).date() <= end_date:
            return [
                VesselTypeActivity("Cargo", 2),
                VesselTypeActivity("Container", 3),
            ]
        return []


def create_client() -> TestClient:
    app = create_app(
        settings_override=Settings(
            repository_mode="mock",
            simulation_auto_start=False,
        )
    )
    return TestClient(app)


def test_normalize_period_defaults_and_rejects_invalid_ranges() -> None:
    today = date(2026, 5, 20)
    assert normalize_period(None, None, today=today) == (
        date(2026, 4, 21),
        today,
    )

    try:
        normalize_period(date(2026, 5, 21), today, today=today)
    except InvalidAnalyticsPeriodError as error:
        assert "on or before" in str(error)
    else:
        raise AssertionError("A reversed date range must be rejected.")

    try:
        normalize_period(date(2025, 5, 19), today, today=today)
    except InvalidAnalyticsPeriodError as error:
        assert "366 days" in str(error)
    else:
        raise AssertionError("A range longer than 366 days must be rejected.")

    try:
        normalize_period(today, today + timedelta(days=1), today=today)
    except InvalidAnalyticsPeriodError as error:
        assert "future" in str(error)
    else:
        raise AssertionError("A future end date must be rejected.")

    try:
        normalize_period(date.min, date.min, today=today)
    except InvalidAnalyticsPeriodError as error:
        assert "too early" in str(error)
    else:
        raise AssertionError(
            "A period without a prior comparison window must be rejected."
        )


def test_analytics_calculations_use_daily_samples_and_period_comparison() -> None:
    today = datetime.now(timezone.utc).date()
    service = AnalyticsService(FixtureAnalyticsRepository(), "mock")

    result = service.overview(
        "halifax",
        today - timedelta(days=2),
        today,
    )

    assert result.arrivals.value == 6
    assert result.departures.value == 4
    assert result.average_turnaround_hours.value == 30
    assert result.average_turnaround_hours.sample_count == 3
    assert result.congestion_index.value == 75
    assert result.period_comparison.arrivals.percent_change == 50
    assert result.simulated is True


def test_analytics_api_filters_ports_and_returns_validated_responses() -> None:
    today = datetime.now(timezone.utc).date().isoformat()
    with create_client() as client:
        halifax = client.get(
            f"{API}/overview",
            params={"port_id": "halifax", "start_date": today, "end_date": today},
        )
        saint_john = client.get(
            f"{API}/vessel-types",
            params={
                "port_id": "saint-john",
                "start_date": today,
                "end_date": today,
            },
        )

    assert halifax.status_code == 200
    overview = AnalyticsOverview.model_validate(halifax.json()["data"])
    assert overview.vessels_observed.value == 10
    assert overview.arrivals.value == 18
    assert overview.average_turnaround_hours.sufficient_data is False
    assert overview.simulated is True

    assert saint_john.status_code == 200
    assert saint_john.json()["data"]["totalVessels"] == 1
    assert saint_john.json()["data"]["items"][0]["vesselType"] == "Container"


def test_analytics_api_returns_empty_and_insufficient_historical_data() -> None:
    old_date = (datetime.now(timezone.utc).date() - timedelta(days=90)).isoformat()
    with create_client() as client:
        response = client.get(
            f"{API}/activity",
            params={
                "port_id": "halifax",
                "start_date": old_date,
                "end_date": old_date,
            },
        )

    assert response.status_code == 200
    assert response.json()["data"]["points"] == []
    assert response.json()["data"]["sufficientData"] is False


def test_analytics_api_validates_dates_and_unknown_ports() -> None:
    today = datetime.now(timezone.utc).date()
    with create_client() as client:
        reversed_range = client.get(
            f"{API}/overview",
            params={
                "port_id": "halifax",
                "start_date": today.isoformat(),
                "end_date": (today - timedelta(days=1)).isoformat(),
            },
        )
        future_range = client.get(
            f"{API}/overview",
            params={
                "port_id": "halifax",
                "start_date": (today + timedelta(days=1)).isoformat(),
                "end_date": (today + timedelta(days=1)).isoformat(),
            },
        )
        unknown_port = client.get(
            f"{API}/overview",
            params={"port_id": "unknown-port"},
        )

    assert reversed_range.status_code == 422
    assert future_range.status_code == 422
    assert unknown_port.status_code == 404


def test_csv_report_is_aggregate_and_identifies_simulated_data() -> None:
    today = datetime.now(timezone.utc).date().isoformat()
    with create_client() as client:
        response = client.get(
            f"{API}/report.csv",
            params={"port_id": "halifax", "start_date": today, "end_date": today},
            headers={"Origin": "http://127.0.0.1:5173"},
        )

    assert response.status_code == 200
    assert response.headers["x-portsafe-simulated"] == "true"
    assert response.headers["access-control-expose-headers"] == (
        "X-PortSafe-Simulated, X-PortSafe-Data-Mode"
    )
    assert "PortSafe simulated aggregate report" in response.text
    assert "No individual vessel trajectories" in response.text
    assert "ps-1042" not in response.text
