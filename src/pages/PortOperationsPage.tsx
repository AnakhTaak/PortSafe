import { useMemo, useState } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { Activity, Anchor, MapPinned, Ship } from "lucide-react";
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

function displayMetric(
  value: number | null,
  sufficient: boolean,
  unit = "",
): string {
  return sufficient && value !== null
    ? `${value.toLocaleString()}${unit ? ` ${unit}` : ""}`
    : "Insufficient data";
}

export function PortOperationsPage(props: Props) {
  if (props.dataMode === "official") {
    return <OfficialPortOperationsPage {...props} />;
  }
  return <SimulationPortOperationsPage {...props} />;
}

function SimulationPortOperationsPage({
  ports,
  selectedPortId,
  onPortChange,
}: Props) {
  const range = useDateRange();
  const [comparisonSelection, setComparisonSelection] = useState("");
  const port = ports.find((item) => item.id === selectedPortId);
  const comparisonPortId = useMemo(() => {
    if (comparisonSelection && comparisonSelection !== selectedPortId) {
      return comparisonSelection;
    }
    return ports.find((item) => item.id !== selectedPortId)?.id ?? selectedPortId;
  }, [comparisonSelection, ports, selectedPortId]);
  const comparisonPort = ports.find((item) => item.id === comparisonPortId);
  const primary = useAggregateReport(selectedPortId, range.startDate, range.endDate);
  const comparison = useAggregateReport(comparisonPortId, range.startDate, range.endDate);

  return (
    <main className="content-page operations-page" aria-labelledby="operations-title">
      <header className="content-page-heading">
        <div>
          <span className="page-eyebrow">PORT CONTROL</span>
          <h1 id="operations-title">Port Operations</h1>
          <p>Review aggregate operational snapshots and compare simulated ports.</p>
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

      <AnalyticsState loading={primary.loading} error={primary.error} />
      {port && (
        <section className="port-info-strip" aria-label="Port information">
          <div className="port-info-icon"><MapPinned size={18} /></div>
          <div><span>PORT</span><strong>{port.name}</strong></div>
          <div><span>REGION</span><strong>{port.region}</strong></div>
          <div><span>REFERENCE POSITION</span><strong>{port.position[1].toFixed(3)}°, {Math.abs(port.position[0]).toFixed(3)}° {port.position[0] < 0 ? "W" : "E"}</strong></div>
          <div><span>MAP REFERENCE ZOOM</span><strong>{port.zoom.toFixed(1)}×</strong></div>
        </section>
      )}

      {primary.report && (
        <>
          <section className="analytics-metrics-grid operations-metrics" aria-label="Aggregate traffic statistics">
            <MetricCard label="VESSELS OBSERVED" metric={primary.report.overview.vesselsObserved} icon={<Ship size={15} />} />
            <MetricCard label="ARRIVALS" metric={primary.report.overview.arrivals} />
            <MetricCard label="DEPARTURES" metric={primary.report.overview.departures} />
            <MetricCard label="TURNAROUND ESTIMATE" metric={primary.report.overview.averageTurnaroundHours} decimals={1} />
            <MetricCard label="CONGESTION INDEX" metric={primary.report.overview.congestionIndex} decimals={1} icon={<Activity size={15} />} />
          </section>

          <div className="operations-content-grid">
            <AnalyticsPanel
              title="Historical port activity"
              subtitle="Daily recorded vessel positions and port-statistic snapshots"
            >
              {primary.report.activity.points.length ? (
                <div className="analytics-chart">
                  <ResponsiveContainer width="100%" height="100%">
                    <LineChart data={primary.report.activity.points} margin={{ top: 8, right: 12, bottom: 4, left: -14 }}>
                      <CartesianGrid stroke="#243449" strokeDasharray="3 5" vertical={false} />
                      <XAxis dataKey="date" tickFormatter={dayLabel} stroke="#718198" tick={{ fontSize: 10 }} />
                      <YAxis stroke="#718198" tick={{ fontSize: 10 }} allowDecimals={false} />
                      <Tooltip contentStyle={tooltipStyle} labelFormatter={(value) => dayLabel(String(value))} />
                      <Line type="monotone" dataKey="vesselsObserved" name="Vessels observed" stroke="#00D4FF" strokeWidth={2} dot={false} />
                      <Line type="monotone" dataKey="arrivals" name="Arrivals" stroke="#10B981" strokeWidth={1.8} dot={false} />
                      <Line type="monotone" dataKey="departures" name="Departures" stroke="#F59E0B" strokeWidth={1.8} dot={false} />
                    </LineChart>
                  </ResponsiveContainer>
                </div>
              ) : (
                <div className="analytics-chart-empty">No historical activity in this date range.</div>
              )}
            </AnalyticsPanel>

            <AnalyticsPanel title="Port comparison" subtitle="Same reporting period; unavailable metrics remain blank">
              <div className="comparison-select-row">
                <span>Compare with</span>
                <select
                  aria-label="Compare with port"
                  value={comparisonPortId}
                  onChange={(event) => setComparisonSelection(event.target.value)}
                >
                  {ports.filter((item) => item.id !== selectedPortId).map((item) => (
                    <option key={item.id} value={item.id}>{item.name}</option>
                  ))}
                </select>
              </div>
              {comparison.error && (
                <div className="analytics-inline-error" role="alert">{comparison.error}</div>
              )}
              <div className="comparison-table-wrap">
                <table className="comparison-table">
                  <thead>
                    <tr><th>Measure</th><th>{port?.name ?? "Selected port"}</th><th>{comparisonPort?.name ?? "Comparison"}</th></tr>
                  </thead>
                  <tbody>
                    <tr>
                      <th>Vessels observed</th>
                      <td>{displayMetric(primary.report.overview.vesselsObserved.value, primary.report.overview.vesselsObserved.sufficientData)}</td>
                      <td>{comparison.report ? displayMetric(comparison.report.overview.vesselsObserved.value, comparison.report.overview.vesselsObserved.sufficientData) : comparison.loading ? "Loading" : "—"}</td>
                    </tr>
                    <tr>
                      <th>Arrivals</th>
                      <td>{displayMetric(primary.report.overview.arrivals.value, primary.report.overview.arrivals.sufficientData)}</td>
                      <td>{comparison.report ? displayMetric(comparison.report.overview.arrivals.value, comparison.report.overview.arrivals.sufficientData) : comparison.loading ? "Loading" : "—"}</td>
                    </tr>
                    <tr>
                      <th>Departures</th>
                      <td>{displayMetric(primary.report.overview.departures.value, primary.report.overview.departures.sufficientData)}</td>
                      <td>{comparison.report ? displayMetric(comparison.report.overview.departures.value, comparison.report.overview.departures.sufficientData) : comparison.loading ? "Loading" : "—"}</td>
                    </tr>
                    <tr>
                      <th>Turnaround</th>
                      <td>{displayMetric(primary.report.overview.averageTurnaroundHours.value, primary.report.overview.averageTurnaroundHours.sufficientData, "h")}</td>
                      <td>{comparison.report ? displayMetric(comparison.report.overview.averageTurnaroundHours.value, comparison.report.overview.averageTurnaroundHours.sufficientData, "h") : comparison.loading ? "Loading" : "—"}</td>
                    </tr>
                  </tbody>
                </table>
              </div>
            </AnalyticsPanel>
          </div>

          <div className="operations-note">
            <Anchor size={14} />
            <span>All indicators are aggregate estimates from simulated records, not live port conditions.</span>
          </div>
        </>
      )}
    </main>
  );
}

function OfficialPortOperationsPage({
  ports,
  selectedPortId,
  onPortChange,
}: Props) {
  const port = ports.find((item) => item.id === selectedPortId);
  const environment = useOfficialEnvironment(selectedPortId, true);

  return (
    <main className="content-page operations-page" aria-labelledby="operations-title">
      <header className="content-page-heading">
        <div>
          <span className="page-eyebrow">PORT CONDITIONS</span>
          <h1 id="operations-title">Port Operations</h1>
          <p>Official local weather and nearby DFO water-level readings for the selected port.</p>
        </div>
        <span className="official-mode-badge"><span /> OFFICIAL PUBLIC DATA</span>
      </header>
      <OfficialDataFilters
        ports={ports}
        selectedPortId={selectedPortId}
        onPortChange={onPortChange}
        note="Environmental observations only · vessel and port-call activity is not sourced here."
      />
      {port && (
        <section className="port-info-strip" aria-label="Port reference information">
          <div className="port-info-icon"><MapPinned size={18} /></div>
          <div><span>PORT</span><strong>{port.name}</strong></div>
          <div><span>REGION</span><strong>{port.region}</strong></div>
          <div><span>REFERENCE POSITION</span><strong>{port.position[1].toFixed(3)}°, {Math.abs(port.position[0]).toFixed(3)}° {port.position[0] < 0 ? "W" : "E"}</strong></div>
        </section>
      )}
      <OfficialEnvironmentPanel state={environment} />
      <p className="official-coverage-note">
        No official port-call or berth occupancy feed is connected. Operational
        vessel counts, arrivals, departures, and turnaround estimates are
        intentionally omitted in Official Data mode.
      </p>
    </main>
  );
}

export default PortOperationsPage;
