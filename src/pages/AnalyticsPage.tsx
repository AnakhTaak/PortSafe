import { useMemo } from "react";
import {
  Bar,
  BarChart,
  CartesianGrid,
  Cell,
  Legend,
  Line,
  LineChart,
  Pie,
  PieChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, Anchor, ArrowDownToLine, ArrowUpFromLine, Clock3, Ship } from "lucide-react";
import { OfficialEnvironmentPanel } from "../components/official/OfficialEnvironmentPanel";
import { OfficialDataFilters } from "../components/official/OfficialDataFilters";
import {
  AnalyticsFilters,
  AnalyticsPanel,
  AnalyticsState,
  MetricCard,
} from "../components/analytics/AnalyticsComponents";
import { useAggregateReport } from "../hooks/useAggregateReport";
import { useDateRange } from "../hooks/useDateRange";
import { useOfficialEnvironment } from "../hooks/useOfficialEnvironment";
import type { DataMode } from "../types/environmental";
import type { Port } from "../types/vessel";

type Props = {
  ports: Port[];
  selectedPortId: string;
  dataMode: DataMode;
  onPortChange: (portId: string) => void;
};

const vesselColors: Record<string, string> = {
  Container: "#00D4FF",
  Cargo: "#10B981",
  Tanker: "#F59E0B",
  Passenger: "#A78BFA",
  Other: "#94A3B8",
};

const tooltipStyle = {
  background: "#0D1928",
  border: "1px solid #2A3D52",
  borderRadius: 6,
  color: "#E8F0F7",
  fontSize: 11,
};

function dayLabel(value: string): string {
  return new Date(`${value}T00:00:00Z`).toLocaleDateString(undefined, {
    month: "short",
    day: "numeric",
    timeZone: "UTC",
  });
}

export function AnalyticsPage(props: Props) {
  if (props.dataMode === "official") {
    return <OfficialAnalyticsPage {...props} />;
  }
  return <SimulationAnalyticsPage {...props} />;
}

function SimulationAnalyticsPage({
  ports,
  selectedPortId,
  onPortChange,
}: Props) {
  const range = useDateRange();
  const { report, loading, error } = useAggregateReport(
    selectedPortId,
    range.startDate,
    range.endDate,
  );
  const turnaroundPoints = useMemo(
    () => report?.activity.points.filter(
      (point) => point.averageTurnaroundHours !== null,
    ) ?? [],
    [report],
  );
  const hasActivity = Boolean(report?.activity.points.length);
  const overview = report?.overview;

  return (
    <main className="content-page analytics-page" aria-labelledby="analytics-title">
      <header className="content-page-heading">
        <div>
          <span className="page-eyebrow">PORT PERFORMANCE</span>
          <h1 id="analytics-title">Analytics</h1>
          <p>Aggregate activity and operating indicators from recorded simulated data.</p>
        </div>
        <span className="page-data-badge"><span /> SIMULATED DATA</span>
      </header>

      <AnalyticsFilters
        ports={ports}
        selectedPortId={selectedPortId}
        onPortChange={onPortChange}
        startDate={range.startDate}
        endDate={range.endDate}
        today={range.today}
        onStartDateChange={range.setStartDate}
        onEndDateChange={range.setEndDate}
      />

      <AnalyticsState loading={loading} error={error} />

      {overview && (
        <>
          <section className="analytics-metrics-grid" aria-label="Period summary">
            <MetricCard
              label="VESSELS OBSERVED"
              metric={overview.vesselsObserved}
              change={overview.periodComparison.vesselsObserved.sufficientData
                ? overview.periodComparison.vesselsObserved.percentChange
                : undefined}
              icon={<Ship size={15} />}
            />
            <MetricCard
              label="ARRIVALS"
              metric={overview.arrivals}
              change={overview.periodComparison.arrivals.sufficientData
                ? overview.periodComparison.arrivals.percentChange
                : undefined}
              icon={<ArrowDownToLine size={15} />}
            />
            <MetricCard
              label="DEPARTURES"
              metric={overview.departures}
              change={overview.periodComparison.departures.sufficientData
                ? overview.periodComparison.departures.percentChange
                : undefined}
              icon={<ArrowUpFromLine size={15} />}
            />
            <MetricCard
              label="AVG. TURNAROUND"
              metric={overview.averageTurnaroundHours}
              decimals={1}
              icon={<Clock3 size={15} />}
            />
            <MetricCard
              label="CONGESTION INDEX"
              metric={overview.congestionIndex}
              decimals={1}
              icon={<Activity size={15} />}
            />
          </section>

          <div className="analytics-charts-grid">
            <AnalyticsPanel
              title="Historical port activity"
              subtitle="Daily recorded vessel positions and port-statistic snapshots"
              className="analytics-panel--wide"
            >
              {hasActivity ? (
                <div className="analytics-chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={report.activity.points} margin={{ top: 8, right: 12, bottom: 4, left: -14 }}>
                      <CartesianGrid stroke="#243449" strokeDasharray="3 5" vertical={false} />
                      <XAxis dataKey="date" tickFormatter={dayLabel} stroke="#718198" tick={{ fontSize: 10 }} />
                      <YAxis stroke="#718198" tick={{ fontSize: 10 }} allowDecimals={false} />
                      <Tooltip contentStyle={tooltipStyle} labelFormatter={(value) => dayLabel(String(value))} />
                      <Legend wrapperStyle={{ color: "#A7B4C4", fontSize: 10 }} />
                      <Line type="monotone" dataKey="vesselsObserved" name="Vessels observed" stroke="#00D4FF" strokeWidth={2} dot={false} connectNulls={false} />
                      <Line type="monotone" dataKey="arrivals" name="Arrivals" stroke="#10B981" strokeWidth={1.8} dot={false} connectNulls={false} />
                      <Line type="monotone" dataKey="departures" name="Departures" stroke="#F59E0B" strokeWidth={1.8} dot={false} connectNulls={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="analytics-chart-empty">No historical activity in this date range.</div>
              )}
            </AnalyticsPanel>

            <AnalyticsPanel
              title="Vessel type distribution"
              subtitle={`${report.vesselTypes.totalVessels} unique vessels observed`}
            >
              {report.vesselTypes.sufficientData ? (
                <div className="analytics-chart analytics-chart--donut">
                  <ResponsiveContainer width="100%" height="100%">
                    <PieChart>
                      <Pie
                        data={report.vesselTypes.items}
                        dataKey="vesselCount"
                        nameKey="vesselType"
                        innerRadius="57%"
                        outerRadius="82%"
                        paddingAngle={3}
                        stroke="none"
                      >
                        {report.vesselTypes.items.map((item) => (
                          <Cell key={item.vesselType} fill={vesselColors[item.vesselType]} />
                        ))}
                      </Pie>
                      <Tooltip contentStyle={tooltipStyle} />
                      <Legend wrapperStyle={{ color: "#A7B4C4", fontSize: 10 }} />
                    </PieChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="analytics-chart-empty">Insufficient vessel-position records for a distribution.</div>
              )}
            </AnalyticsPanel>

            <AnalyticsPanel
              title="Turnaround estimates"
              subtitle="Daily persisted average estimates; at least three sample days required"
            >
              {turnaroundPoints.length > 0 ? (
                <div className="analytics-chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <BarChart data={turnaroundPoints} margin={{ top: 8, right: 8, bottom: 4, left: -14 }}>
                      <CartesianGrid stroke="#243449" strokeDasharray="3 5" vertical={false} />
                      <XAxis dataKey="date" tickFormatter={dayLabel} stroke="#718198" tick={{ fontSize: 10 }} />
                      <YAxis stroke="#718198" tick={{ fontSize: 10 }} unit="h" />
                      <Tooltip contentStyle={tooltipStyle} labelFormatter={(value) => dayLabel(String(value))} />
                      <Bar dataKey="averageTurnaroundHours" name="Average hours" fill="#00D4FF" radius={[3, 3, 0, 0]} />
                    </BarChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="analytics-chart-empty">
                  {overview.averageTurnaroundHours.note ?? "No turnaround samples for this period."}
                </div>
              )}
            </AnalyticsPanel>

            <AnalyticsPanel title="Data quality" subtitle="Recorded source and sample coverage">
              <div className="analytics-data-quality">
                <div><span>Source</span><strong>{overview.dataSource === "postgresql" ? "PostgreSQL simulation records" : "Mock demonstration records"}</strong></div>
                <div><span>Position observations</span><strong>{overview.positionObservations.sampleCount.toLocaleString()}</strong></div>
                <div><span>Daily statistic samples</span><strong>{overview.arrivals.sampleCount.toLocaleString()}</strong></div>
                <div><span>Comparison</span><strong>{overview.periodComparison.arrivals.sufficientData ? "Available" : "Insufficient history"}</strong></div>
                <p><Anchor size={13} /> Charts include only persisted or explicitly provided simulated observations.</p>
              </div>
            </AnalyticsPanel>
          </div>
        </>
      )}
    </main>
  );
}

function OfficialAnalyticsPage({
  ports,
  selectedPortId,
  onPortChange,
}: Props) {
  const environment = useOfficialEnvironment(selectedPortId, true);

  return (
    <main className="content-page analytics-page" aria-labelledby="analytics-title">
      <header className="content-page-heading">
        <div>
          <span className="page-eyebrow">OFFICIAL ENVIRONMENTAL INDICATORS</span>
          <h1 id="analytics-title">Analytics</h1>
          <p>Attributed Canadian weather and water-level observations; no vessel activity is inferred.</p>
        </div>
        <span className="official-mode-badge"><span /> OFFICIAL PUBLIC DATA</span>
      </header>
      <OfficialDataFilters
        ports={ports}
        selectedPortId={selectedPortId}
        onPortChange={onPortChange}
        note="Tide history is limited to the DFO station's available 7-day window."
      />
      <OfficialEnvironmentPanel state={environment} />
      <p className="official-coverage-note">
        Official public sources do not provide comparable real-time port calls,
        arrivals, departures, or turnaround records for these ports. Those
        commercial activity measures remain available only in clearly labelled
        simulation mode.
      </p>
    </main>
  );
}

export default AnalyticsPage;
