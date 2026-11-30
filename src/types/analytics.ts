import type { VesselType } from "./vessel";

export type AnalyticsDataSource = "mock" | "postgresql";

export type AnalyticsMetric = {
  value: number | null;
  unit: string;
  sampleCount: number;
  sufficientData: boolean;
  note: string | null;
};

export type MetricChange = {
  previousValue: number | null;
  percentChange: number | null;
  sufficientData: boolean;
  note: string | null;
};

export type AnalyticsOverview = {
  portId: string;
  startDate: string;
  endDate: string;
  generatedAt: string;
  dataSource: AnalyticsDataSource;
  vesselsObserved: AnalyticsMetric;
  positionObservations: AnalyticsMetric;
  arrivals: AnalyticsMetric;
  departures: AnalyticsMetric;
  averageTurnaroundHours: AnalyticsMetric;
  congestionIndex: AnalyticsMetric;
  periodComparison: {
    previousStartDate: string;
    previousEndDate: string;
    vesselsObserved: MetricChange;
    arrivals: MetricChange;
    departures: MetricChange;
  };
  simulated: true;
};

export type ActivityPoint = {
  date: string;
  vesselsObserved: number | null;
  positionObservations: number | null;
  arrivals: number | null;
  departures: number | null;
  activeVessels: number | null;
  averageTurnaroundHours: number | null;
};

export type AnalyticsActivity = {
  portId: string;
  startDate: string;
  endDate: string;
  dataSource: AnalyticsDataSource;
  points: ActivityPoint[];
  sufficientData: boolean;
  simulated: true;
};

export type VesselTypeCount = {
  vesselType: VesselType;
  vesselCount: number;
  sharePercent: number;
};

export type VesselTypeDistribution = {
  portId: string;
  startDate: string;
  endDate: string;
  dataSource: AnalyticsDataSource;
  totalVessels: number;
  items: VesselTypeCount[];
  sufficientData: boolean;
  simulated: true;
};

export type AnalyticsTurnaround = {
  portId: string;
  startDate: string;
  endDate: string;
  dataSource: AnalyticsDataSource;
  averageTurnaroundHours: AnalyticsMetric;
  sufficientData: boolean;
  simulated: true;
};

export type AnalyticsCongestion = {
  portId: string;
  startDate: string;
  endDate: string;
  dataSource: AnalyticsDataSource;
  congestionIndex: AnalyticsMetric;
  definition: string;
  sufficientData: boolean;
  simulated: true;
};

export type AggregateReport = {
  overview: AnalyticsOverview;
  activity: AnalyticsActivity;
  vesselTypes: VesselTypeDistribution;
  turnaround: AnalyticsTurnaround;
  congestion: AnalyticsCongestion;
  simulated: true;
};
