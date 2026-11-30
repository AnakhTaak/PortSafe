from datetime import date, datetime, timedelta, timezone

from app.models.analytics import (
    ActivityPoint,
    AggregateReport,
    AnalyticsActivity,
    AnalyticsCongestion,
    AnalyticsMetric,
    AnalyticsOverview,
    AnalyticsTurnaround,
    MetricChange,
    PeriodComparison,
    VesselTypeCount,
    VesselTypeDistribution,
)
from app.repositories.analytics import (
    AnalyticsRepository,
    DailyPortStatistics,
    DailyPositionActivity,
    PositionSummary,
    VesselTypeActivity,
)

MIN_RELIABLE_DAILY_SAMPLES = 3
MAX_PERIOD_DAYS = 366
CONGESTION_DEFINITION = (
    "Mean daily active vessels as a percentage of the busiest daily count "
    "in the selected period. This is a relative demonstration index, not "
    "a measure of port capacity."
)


class InvalidAnalyticsPeriodError(ValueError):
    pass


def normalize_period(
    start_date: date | None,
    end_date: date | None,
    *,
    today: date | None = None,
) -> tuple[date, date]:
    current_day = today or datetime.now(timezone.utc).date()
    normalized_end = end_date or current_day
    normalized_start = start_date or normalized_end - timedelta(days=29)
    if normalized_start > normalized_end:
        raise InvalidAnalyticsPeriodError(
            "start_date must be on or before end_date."
        )
    if normalized_end > current_day:
        raise InvalidAnalyticsPeriodError("end_date cannot be in the future.")
    period_days = (normalized_end - normalized_start).days + 1
    if period_days > MAX_PERIOD_DAYS:
        raise InvalidAnalyticsPeriodError(
            f"The selected period cannot exceed {MAX_PERIOD_DAYS} days."
        )
    try:
        normalized_start - timedelta(days=period_days)
    except OverflowError as error:
        raise InvalidAnalyticsPeriodError(
            "The selected period is too early to calculate a comparison window."
        ) from error
    return normalized_start, normalized_end


class AnalyticsService:
    def __init__(
        self,
        repository: AnalyticsRepository,
        data_source: str,
    ) -> None:
        self._repository = repository
        self._data_source = data_source

    def _data(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
    ) -> tuple[
        PositionSummary,
        list[DailyPositionActivity],
        list[DailyPortStatistics],
        list[VesselTypeActivity],
    ]:
        return (
            self._repository.get_position_summary(port_id, start_date, end_date),
            self._repository.get_daily_position_activity(
                port_id, start_date, end_date
            ),
            self._repository.get_daily_port_statistics(port_id, start_date, end_date),
            self._repository.get_vessel_type_activity(port_id, start_date, end_date),
        )

    @staticmethod
    def _metric(
        value: int | float | None,
        unit: str,
        sample_count: int,
        sufficient_data: bool,
        note: str | None = None,
    ) -> AnalyticsMetric:
        return AnalyticsMetric(
            value=value if sufficient_data else None,
            unit=unit,
            sample_count=sample_count,
            sufficient_data=sufficient_data,
            note=None if sufficient_data else note,
        )

    @staticmethod
    def _change(
        current_value: int | float | None,
        previous_value: int | float | None,
        sufficient_data: bool,
    ) -> MetricChange:
        if not sufficient_data or current_value is None or previous_value is None:
            return MetricChange(
                sufficient_data=False,
                note="A comparable period does not have enough recorded data.",
            )
        if previous_value == 0:
            return MetricChange(
                previous_value=previous_value,
                sufficient_data=False,
                note="Percent change is undefined because the previous value is zero.",
            )
        return MetricChange(
            previous_value=previous_value,
            percent_change=round(
                (current_value - previous_value) / previous_value * 100,
                1,
            ),
            sufficient_data=True,
        )

    @staticmethod
    def _merge_activity(
        positions: list[DailyPositionActivity],
        statistics: list[DailyPortStatistics],
    ) -> list[ActivityPoint]:
        position_by_day = {item.day: item for item in positions}
        statistics_by_day = {item.day: item for item in statistics}
        days = sorted(position_by_day.keys() | statistics_by_day.keys())
        return [
            ActivityPoint(
                date=day,
                vessels_observed=(
                    position_by_day[day].vessel_count
                    if day in position_by_day
                    else None
                ),
                position_observations=(
                    position_by_day[day].observation_count
                    if day in position_by_day
                    else None
                ),
                arrivals=(
                    statistics_by_day[day].arrivals
                    if day in statistics_by_day
                    else None
                ),
                departures=(
                    statistics_by_day[day].departures
                    if day in statistics_by_day
                    else None
                ),
                active_vessels=(
                    statistics_by_day[day].active_vessels
                    if day in statistics_by_day
                    else None
                ),
                average_turnaround_hours=(
                    statistics_by_day[day].average_turnaround_hours
                    if day in statistics_by_day
                    else None
                ),
            )
            for day in days
        ]

    def _turnaround_metric(
        self,
        statistics: list[DailyPortStatistics],
    ) -> AnalyticsMetric:
        samples = len(statistics)
        average = (
            sum(item.average_turnaround_hours for item in statistics) / samples
            if samples
            else None
        )
        enough_data = samples >= MIN_RELIABLE_DAILY_SAMPLES
        return self._metric(
            round(average, 2) if average is not None else None,
            "hours",
            samples,
            enough_data,
            f"At least {MIN_RELIABLE_DAILY_SAMPLES} daily snapshots are required.",
        )

    def _congestion_metric(
        self,
        statistics: list[DailyPortStatistics],
    ) -> AnalyticsMetric:
        samples = len(statistics)
        enough_data = samples >= MIN_RELIABLE_DAILY_SAMPLES
        if not enough_data:
            return self._metric(
                None,
                "% of period peak",
                samples,
                False,
                f"At least {MIN_RELIABLE_DAILY_SAMPLES} daily snapshots are required.",
            )
        peak = max(item.active_vessels for item in statistics)
        value = (
            sum(item.active_vessels for item in statistics) / samples / peak * 100
            if peak
            else 0.0
        )
        return self._metric(
            round(value, 1),
            "% of period peak",
            samples,
            True,
        )

    def _overview_for(
        self,
        port_id: str,
        start_date: date,
        end_date: date,
        summary: PositionSummary,
        statistics: list[DailyPortStatistics],
    ) -> AnalyticsOverview:
        period_days = (end_date - start_date).days + 1
        previous_start = start_date - timedelta(days=period_days)
        previous_end = start_date - timedelta(days=1)
        previous_summary = self._repository.get_position_summary(
            port_id, previous_start, previous_end
        )
        previous_statistics = self._repository.get_daily_port_statistics(
            port_id, previous_start, previous_end
        )
        arrivals = sum(item.arrivals for item in statistics)
        departures = sum(item.departures for item in statistics)
        previous_arrivals = sum(item.arrivals for item in previous_statistics)
        previous_departures = sum(item.departures for item in previous_statistics)
        return AnalyticsOverview(
            port_id=port_id,
            start_date=start_date,
            end_date=end_date,
            generated_at=datetime.now(timezone.utc),
            data_source=self._data_source,
            vessels_observed=self._metric(
                summary.vessel_count,
                "vessels",
                summary.vessel_count,
                summary.vessel_count > 0,
                "No simulated vessel positions were recorded in this period.",
            ),
            position_observations=self._metric(
                summary.observation_count,
                "observations",
                summary.observation_count,
                summary.observation_count > 0,
                "No simulated vessel positions were recorded in this period.",
            ),
            arrivals=self._metric(
                arrivals,
                "arrivals",
                len(statistics),
                bool(statistics),
                "No daily port-statistic snapshots were recorded in this period.",
            ),
            departures=self._metric(
                departures,
                "departures",
                len(statistics),
                bool(statistics),
                "No daily port-statistic snapshots were recorded in this period.",
            ),
            average_turnaround_hours=self._turnaround_metric(statistics),
            congestion_index=self._congestion_metric(statistics),
            period_comparison=PeriodComparison(
                previous_start_date=previous_start,
                previous_end_date=previous_end,
                vessels_observed=self._change(
                    summary.vessel_count,
                    previous_summary.vessel_count,
                    summary.vessel_count > 0 and previous_summary.vessel_count > 0,
                ),
                arrivals=self._change(
                    arrivals,
                    previous_arrivals,
                    bool(statistics) and bool(previous_statistics),
                ),
                departures=self._change(
                    departures,
                    previous_departures,
                    bool(statistics) and bool(previous_statistics),
                ),
            ),
        )

    def overview(
        self,
        port_id: str,
        start_date: date | None,
        end_date: date | None,
    ) -> AnalyticsOverview:
        start, end = normalize_period(start_date, end_date)
        summary = self._repository.get_position_summary(port_id, start, end)
        statistics = self._repository.get_daily_port_statistics(port_id, start, end)
        return self._overview_for(port_id, start, end, summary, statistics)

    def activity(
        self,
        port_id: str,
        start_date: date | None,
        end_date: date | None,
    ) -> AnalyticsActivity:
        start, end = normalize_period(start_date, end_date)
        positions = self._repository.get_daily_position_activity(
            port_id, start, end
        )
        statistics = self._repository.get_daily_port_statistics(port_id, start, end)
        points = self._merge_activity(positions, statistics)
        return AnalyticsActivity(
            port_id=port_id,
            start_date=start,
            end_date=end,
            data_source=self._data_source,
            points=points,
            sufficient_data=bool(points),
        )

    def vessel_types(
        self,
        port_id: str,
        start_date: date | None,
        end_date: date | None,
    ) -> VesselTypeDistribution:
        start, end = normalize_period(start_date, end_date)
        counts = self._repository.get_vessel_type_activity(port_id, start, end)
        total = sum(item.vessel_count for item in counts)
        items = [
            VesselTypeCount(
                vessel_type=item.vessel_type,
                vessel_count=item.vessel_count,
                share_percent=round(item.vessel_count / total * 100, 1),
            )
            for item in counts
        ] if total else []
        return VesselTypeDistribution(
            port_id=port_id,
            start_date=start,
            end_date=end,
            data_source=self._data_source,
            total_vessels=total,
            items=items,
            sufficient_data=total > 0,
        )

    def turnaround(
        self,
        port_id: str,
        start_date: date | None,
        end_date: date | None,
    ) -> AnalyticsTurnaround:
        start, end = normalize_period(start_date, end_date)
        statistics = self._repository.get_daily_port_statistics(
            port_id, start, end
        )
        metric = self._turnaround_metric(statistics)
        return AnalyticsTurnaround(
            port_id=port_id,
            start_date=start,
            end_date=end,
            data_source=self._data_source,
            average_turnaround_hours=metric,
            sufficient_data=metric.sufficient_data,
        )

    def congestion(
        self,
        port_id: str,
        start_date: date | None,
        end_date: date | None,
    ) -> AnalyticsCongestion:
        start, end = normalize_period(start_date, end_date)
        statistics = self._repository.get_daily_port_statistics(
            port_id, start, end
        )
        metric = self._congestion_metric(statistics)
        return AnalyticsCongestion(
            port_id=port_id,
            start_date=start,
            end_date=end,
            data_source=self._data_source,
            congestion_index=metric,
            definition=CONGESTION_DEFINITION,
            sufficient_data=metric.sufficient_data,
        )

    def report(
        self,
        port_id: str,
        start_date: date | None,
        end_date: date | None,
    ) -> AggregateReport:
        start, end = normalize_period(start_date, end_date)
        data = self._data(port_id, start, end)
        overview = self._overview_for(port_id, start, end, data[0], data[2])
        activity = AnalyticsActivity(
            port_id=port_id,
            start_date=start,
            end_date=end,
            data_source=self._data_source,
            points=self._merge_activity(data[1], data[2]),
            sufficient_data=bool(data[1] or data[2]),
        )
        total = sum(item.vessel_count for item in data[3])
        vessel_types = VesselTypeDistribution(
            port_id=port_id,
            start_date=start,
            end_date=end,
            data_source=self._data_source,
            total_vessels=total,
            items=[
                VesselTypeCount(
                    vessel_type=item.vessel_type,
                    vessel_count=item.vessel_count,
                    share_percent=round(item.vessel_count / total * 100, 1),
                )
                for item in data[3]
            ] if total else [],
            sufficient_data=total > 0,
        )
        return AggregateReport(
            overview=overview,
            activity=activity,
            vessel_types=vessel_types,
            turnaround=AnalyticsTurnaround(
                port_id=port_id,
                start_date=start,
                end_date=end,
                data_source=self._data_source,
                average_turnaround_hours=self._turnaround_metric(data[2]),
                sufficient_data=len(data[2]) >= MIN_RELIABLE_DAILY_SAMPLES,
            ),
            congestion=AnalyticsCongestion(
                port_id=port_id,
                start_date=start,
                end_date=end,
                data_source=self._data_source,
                congestion_index=self._congestion_metric(data[2]),
                definition=CONGESTION_DEFINITION,
                sufficient_data=len(data[2]) >= MIN_RELIABLE_DAILY_SAMPLES,
            ),
        )
