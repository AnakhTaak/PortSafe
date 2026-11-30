import { ArrowDownToLine, ArrowUpFromLine, Clock3, Ship } from "lucide-react";
import type { PortStatistics } from "../../types/vessel";

type Props = {
  statistics: PortStatistics;
  loading: boolean;
};

export function StatsStrip({ statistics, loading }: Props) {
  const metrics = [
    { label: "ACTIVE VESSELS", value: loading ? "—" : statistics.activeVessels, change: "in harbour", icon: Ship },
    { label: "ARRIVALS TODAY", value: loading ? "—" : statistics.arrivalsToday, change: "+3 from yesterday", icon: ArrowDownToLine },
    { label: "DEPARTURES TODAY", value: loading ? "—" : statistics.departuresToday, change: "next at 15:20", icon: ArrowUpFromLine },
    { label: "AVG. TURNAROUND", value: loading ? "—" : statistics.averageTurnaroundHours.toFixed(1), unit: "hrs", change: "−2.4% this week", icon: Clock3 },
  ];

  return (
    <section className="stats-strip" aria-label="Simulated port statistics" aria-busy={loading}>
      <div className="stats-heading">
        <span className="stats-kicker">PORT OVERVIEW</span>
        <span className="stats-simulation-label">SIMULATED DATA</span>
      </div>
      <div className="stats-metrics">
        {metrics.map(({ label, value, unit, change, icon: Icon }) => (
          <div className="stat-item" key={label}>
            <div className="stat-icon"><Icon size={16} strokeWidth={1.7} /></div>
            <div className="stat-copy">
              <span className="stat-label">{label}</span>
              <div className="stat-value-line">
                <strong>{value}</strong>{unit && <span className="stat-unit">{unit}</span>}
                <span className="stat-change">{change}</span>
              </div>
            </div>
          </div>
        ))}
      </div>
    </section>
  );
}
