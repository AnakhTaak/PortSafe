from datetime import date, datetime
from typing import Literal

from pydantic import Field

from app.models.domain import ApiModel

AnalyticsDataSource = Literal["mock", "postgresql"]


class AnalyticsMetric(ApiModel):
    value: int | float | None = None
    unit: str
    sample_count: int = Field(ge=0)
    sufficient_data: bool
    note: str | None = None


class MetricChange(ApiModel):
    previous_value: int | float | None = None
    percent_change: float | None = None
    sufficient_data: bool
    note: str | None = None


class PeriodComparison(ApiModel):
    previous_start_date: date
    previous_end_date: date
    vessels_observed: MetricChange
    arrivals: MetricChange
    departures: MetricChange


class AnalyticsOverview(ApiModel):
    port_id: str
    start_date: date
    end_date: date
    generated_at: datetime
    data_source: AnalyticsDataSource
    vessels_observed: AnalyticsMetric
    position_observations: AnalyticsMetric
    arrivals: AnalyticsMetric
    departures: AnalyticsMetric
    average_turnaround_hours: AnalyticsMetric
    congestion_index: AnalyticsMetric
    period_comparison: PeriodComparison
    simulated: Literal[True] = True


class ActivityPoint(ApiModel):
    date: date
    vessels_observed: int | None = None
    position_observations: int | None = None
    arrivals: int | None = None
    departures: int | None = None
    active_vessels: int | None = None
    average_turnaround_hours: float | None = None


class AnalyticsActivity(ApiModel):
    port_id: str
    start_date: date
    end_date: date
    data_source: AnalyticsDataSource
    points: list[ActivityPoint]
    sufficient_data: bool
    simulated: Literal[True] = True


class VesselTypeCount(ApiModel):
    vessel_type: Literal["Container", "Cargo", "Tanker", "Passenger", "Other"]
    vessel_count: int = Field(ge=0)
    share_percent: float = Field(ge=0, le=100)


class VesselTypeDistribution(ApiModel):
    port_id: str
    start_date: date
    end_date: date
    data_source: AnalyticsDataSource
    total_vessels: int = Field(ge=0)
    items: list[VesselTypeCount]
    sufficient_data: bool
    simulated: Literal[True] = True


class AnalyticsTurnaround(ApiModel):
    port_id: str
    start_date: date
    end_date: date
    data_source: AnalyticsDataSource
    average_turnaround_hours: AnalyticsMetric
    sufficient_data: bool
    simulated: Literal[True] = True


class AnalyticsCongestion(ApiModel):
    port_id: str
    start_date: date
    end_date: date
    data_source: AnalyticsDataSource
    congestion_index: AnalyticsMetric
    definition: str
    sufficient_data: bool
    simulated: Literal[True] = True


class AggregateReport(ApiModel):
    overview: AnalyticsOverview
    activity: AnalyticsActivity
    vessel_types: VesselTypeDistribution
    turnaround: AnalyticsTurnaround
    congestion: AnalyticsCongestion
    simulated: Literal[True] = True
