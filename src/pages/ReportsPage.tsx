import { useState } from "react";
import { Download, FileSpreadsheet, ShieldCheck } from "lucide-react";
import {
  AnalyticsFilters,
  AnalyticsPanel,
  AnalyticsState,
  MetricCard,
} from "../components/analytics/AnalyticsComponents";
import { useAggregateReport } from "../hooks/useAggregateReport";
import { useDateRange } from "../hooks/useDateRange";
import { portsafeApi } from "../services/portsafeApi";
import type { Port } from "../types/vessel";

type Props = {
  ports: Port[];
  selectedPortId: string;
  onPortChange: (portId: string) => void;
};

export function ReportsPage({ ports, selectedPortId, onPortChange }: Props) {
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

export default ReportsPage;
