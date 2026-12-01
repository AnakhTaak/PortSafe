import { useState } from "react";
import { Download, FileSpreadsheet, ShieldCheck } from "lucide-react";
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
import { environmentalApi } from "../services/environmentalApi";
import { portsafeApi } from "../services/portsafeApi";
import type { DataMode } from "../types/environmental";
import type { Port } from "../types/vessel";

type Props = {
  ports: Port[];
  selectedPortId: string;
  dataMode: DataMode;
  onPortChange: (portId: string) => void;
};

export function ReportsPage(props: Props) {
  if (props.dataMode === "official") {
    return <OfficialReportsPage {...props} />;
  }
  return <SimulationReportsPage {...props} />;
}

function SimulationReportsPage({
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
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const downloadCsv = async () => {
    setExporting(true);
    setExportError(null);
    try {
      const blob = await portsafeApi.downloadAggregateReport(
        selectedPortId,
        range.startDate,
        range.endDate,
      );
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `portsafe-simulated-${selectedPortId}-${range.startDate}-${range.endDate}.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (reason: unknown) {
      setExportError(
        reason instanceof Error ? reason.message : "The report could not be exported.",
      );
    } finally {
      setExporting(false);
    }
  };

  return (
    <main className="content-page reports-page" aria-labelledby="reports-title">
      <header className="content-page-heading">
        <div>
          <span className="page-eyebrow">AGGREGATE EXPORTS</span>
          <h1 id="reports-title">Reports</h1>
          <p>Preview and export port-level simulated statistics. No vessel trajectories are included.</p>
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

      {report && (
        <>
          <AnalyticsPanel
            title="Report preview"
            subtitle={`${report.overview.startDate} through ${report.overview.endDate} · ${report.overview.dataSource === "postgresql" ? "PostgreSQL simulated records" : "Mock demonstration records"}`}
            className="report-preview-panel"
          >
            <div className="report-preview-summary">
              <div>
                <span>REPORT PORT</span>
                <strong>{ports.find((port) => port.id === report.overview.portId)?.name ?? report.overview.portId}</strong>
              </div>
              <div>
                <span>GENERATED (UTC)</span>
                <strong>{new Date(report.overview.generatedAt).toLocaleString(undefined, { timeZone: "UTC", dateStyle: "medium", timeStyle: "short" })}</strong>
              </div>
              <div>
                <span>DATA SOURCE</span>
                <strong>{report.overview.dataSource === "postgresql" ? "Persisted simulated records" : "In-memory simulated dataset"}</strong>
              </div>
              <div className="report-simulation-stamp"><ShieldCheck size={15} /> SIMULATED · NOT LIVE AIS</div>
            </div>

            <section className="analytics-metrics-grid report-metrics" aria-label="Report aggregate metrics">
              <MetricCard label="VESSELS OBSERVED" metric={report.overview.vesselsObserved} />
              <MetricCard label="ARRIVALS" metric={report.overview.arrivals} />
              <MetricCard label="DEPARTURES" metric={report.overview.departures} />
              <MetricCard label="AVG. TURNAROUND" metric={report.overview.averageTurnaroundHours} decimals={1} />
              <MetricCard label="CONGESTION INDEX" metric={report.overview.congestionIndex} decimals={1} />
            </section>

            <div className="report-tables">
              <div className="report-table-block">
                <h3>Daily aggregate activity</h3>
                {report.activity.points.length ? (
                  <div className="comparison-table-wrap">
                    <table className="comparison-table report-table">
                      <thead><tr><th>Date (UTC)</th><th>Vessels</th><th>Positions</th><th>Arrivals</th><th>Departures</th></tr></thead>
                      <tbody>
                        {report.activity.points.map((point) => (
                          <tr key={point.date}>
                            <td>{point.date}</td>
                            <td>{point.vesselsObserved ?? "—"}</td>
                            <td>{point.positionObservations?.toLocaleString() ?? "—"}</td>
                            <td>{point.arrivals ?? "—"}</td>
                            <td>{point.departures ?? "—"}</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="report-empty">No daily aggregate records exist in this period.</p>
                )}
              </div>
              <div className="report-table-block">
                <h3>Vessel type distribution</h3>
                {report.vesselTypes.items.length ? (
                  <div className="comparison-table-wrap">
                    <table className="comparison-table report-table">
                      <thead><tr><th>Type</th><th>Vessels</th><th>Share</th></tr></thead>
                      <tbody>
                        {report.vesselTypes.items.map((item) => (
                          <tr key={item.vesselType}>
                            <td>{item.vesselType}</td><td>{item.vesselCount}</td><td>{item.sharePercent}%</td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                ) : (
                  <p className="report-empty">No vessel-position records exist in this period.</p>
                )}
              </div>
            </div>
          </AnalyticsPanel>

          <div className="report-actions">
            <div><FileSpreadsheet size={16} /><span>Aggregate CSV only; no individual positions or trajectories.</span></div>
            <button type="button" className="report-export-button" disabled={exporting || range.invalid} onClick={() => void downloadCsv()}>
              <Download size={15} /> {exporting ? "Preparing CSV..." : "Export CSV"}
            </button>
          </div>
          {exportError && <p className="analytics-inline-error" role="alert">{exportError}</p>}
        </>
      )}
    </main>
  );
}

function OfficialReportsPage({
  ports,
  selectedPortId,
  onPortChange,
}: Props) {
  const environment = useOfficialEnvironment(selectedPortId, true);
  const [exporting, setExporting] = useState(false);
  const [exportError, setExportError] = useState<string | null>(null);

  const downloadCsv = async () => {
    setExporting(true);
    setExportError(null);
    try {
      const blob = await environmentalApi.downloadReport(selectedPortId, 7);
      const url = URL.createObjectURL(blob);
      const link = document.createElement("a");
      link.href = url;
      link.download = `portsafe-official-environmental-${selectedPortId}-7d.csv`;
      document.body.appendChild(link);
      link.click();
      link.remove();
      setTimeout(() => URL.revokeObjectURL(url), 1000);
    } catch (reason: unknown) {
      setExportError(
        reason instanceof Error ? reason.message : "The official report could not be exported.",
      );
    } finally {
      setExporting(false);
    }
  };

  const weather = environment.weather;
  const tides = environment.tides;

  return (
    <main className="content-page reports-page" aria-labelledby="reports-title">
      <header className="content-page-heading">
        <div>
          <span className="page-eyebrow">OFFICIAL SOURCE EXPORTS</span>
          <h1 id="reports-title">Reports</h1>
          <p>Preview and export attributed ECCC weather and DFO water-level records.</p>
        </div>
        <span className="official-mode-badge"><span /> OFFICIAL PUBLIC DATA</span>
      </header>
      <OfficialDataFilters
        ports={ports}
        selectedPortId={selectedPortId}
        onPortChange={onPortChange}
        note="Environmental records only · DFO range limited to 7 days."
      />

      <section className="analytics-panel official-report-preview">
        <header className="analytics-panel-heading">
          <div>
            <h2>Official report preview</h2>
            <p>
              {environment.generatedAt
                ? `Generated ${new Date(environment.generatedAt).toLocaleString(undefined, { timeZone: "UTC", dateStyle: "medium", timeStyle: "short" })} UTC`
                : "Waiting for official source responses"}
            </p>
          </div>
        </header>
        <div className="official-report-summary">
          <div><span>PORT</span><strong>{ports.find((port) => port.id === selectedPortId)?.name ?? selectedPortId}</strong></div>
          <div><span>WEATHER SOURCE</span><strong>{weather?.current?.stationName ?? "Unavailable"}</strong></div>
          <div><span>TIDE STATION</span><strong>{tides ? `${tides.stationName} · ${tides.stationCode}` : "Unavailable"}</strong></div>
          <div><span>OBSERVED LEVELS</span><strong>{tides?.observations.length.toLocaleString() ?? "—"}</strong></div>
          <div><span>PREDICTIONS</span><strong>{tides?.predictions.length.toLocaleString() ?? "—"}</strong></div>
          <div><span>MARINE WARNINGS</span><strong>{weather?.marine?.warnings.length.toLocaleString() ?? "—"}</strong></div>
        </div>
        <div className="official-report-attributions">
          <p>{weather?.attribution ?? "Weather data provided by Environment and Climate Change Canada."}</p>
          <p>{tides?.attribution ?? "Water-level observations and predictions provided by Fisheries and Oceans Canada."}</p>
          <span>Generated at {environment.generatedAt ? new Date(environment.generatedAt).toISOString() : "not yet available"} · SIMULATED: NO</span>
        </div>
      </section>

      {environment.error && (
        <p className="official-inline-error" role="alert">{environment.error}</p>
      )}
      <div className="report-actions">
        <div><FileSpreadsheet size={16} /><span>Official environmental data only; no vessel positions or simulated activity.</span></div>
        <button
          type="button"
          className="report-export-button"
          disabled={exporting}
          onClick={() => void downloadCsv()}
        >
          <Download size={15} /> {exporting ? "Preparing CSV..." : "Export official CSV"}
        </button>
      </div>
      {exportError && <p className="analytics-inline-error" role="alert">{exportError}</p>}
    </main>
  );
}

export default ReportsPage;
