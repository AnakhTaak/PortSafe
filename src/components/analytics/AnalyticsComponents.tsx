import type { ReactNode } from "react";
import { AlertCircle, Anchor, LoaderCircle } from "lucide-react";
import type { AnalyticsMetric } from "../../types/analytics";
import type { Port } from "../../types/vessel";

type FilterProps = {
  ports: Port[];
  selectedPortId: string;
  onPortChange: (portId: string) => void;
  startDate: string;
  endDate: string;
  today: string;
  onStartDateChange: (value: string) => void;
  onEndDateChange: (value: string) => void;
};

export function AnalyticsFilters({
  ports,
  selectedPortId,
  onPortChange,
  startDate,
  endDate,
  today,
  onStartDateChange,
  onEndDateChange,
}: FilterProps) {
  return (
    <div className="analytics-filters" aria-label="Analytics filters">
      <label className="analytics-filter">
        <span>Port</span>
        <select
          value={selectedPortId}
          aria-label="Analytics port"
          onChange={(event) => onPortChange(event.target.value)}
        >
          {ports.map((port) => (
            <option key={port.id} value={port.id}>{port.name}</option>
          ))}
        </select>
      </label>
      <label className="analytics-filter">
        <span>From</span>
        <input
          type="date"
          aria-label="Analytics start date"
          value={startDate}
          max={today}
          onChange={(event) => onStartDateChange(event.target.value)}
        />
      </label>
      <label className="analytics-filter">
        <span>To</span>
        <input
          type="date"
          aria-label="Analytics end date"
          value={endDate}
          max={today}
          onChange={(event) => onEndDateChange(event.target.value)}
        />
      </label>
      <span className="analytics-simulated"><span /> SIMULATED DATA</span>
    </div>
  );
}

type MetricCardProps = {
  label: string;
  metric: AnalyticsMetric;
  change?: number | null;
  icon?: ReactNode;
  decimals?: number;
};

export function MetricCard({
  label,
  metric,
  change,
  icon,
  decimals = 0,
}: MetricCardProps) {
  const value = metric.sufficientData && metric.value !== null
    ? metric.value.toLocaleString(undefined, {
      minimumFractionDigits: decimals,
      maximumFractionDigits: decimals,
    })
    : "—";

  return (
    <article className="analytics-metric-card">
      <div className="analytics-metric-top">
        <span>{label}</span>
        {icon && <span className="analytics-metric-icon">{icon}</span>}
      </div>
      <div className="analytics-metric-value">
        <strong>{value}</strong>
        {metric.sufficientData && <small>{metric.unit}</small>}
      </div>
      <div className="analytics-metric-foot">
        <span>
          {metric.sufficientData
            ? `${metric.sampleCount.toLocaleString()} sample${metric.sampleCount === 1 ? "" : "s"}`
            : metric.note ?? "Insufficient recorded data"}
        </span>
        {change !== undefined && change !== null && (
          <span className={change >= 0 ? "analytics-change-up" : "analytics-change-down"}>
            {change > 0 ? "+" : ""}{change}% vs prior period
          </span>
        )}
      </div>
    </article>
  );
}

export function AnalyticsPanel({
  title,
  subtitle,
  children,
  className = "",
}: {
  title: string;
  subtitle?: string;
  children: ReactNode;
  className?: string;
}) {
  return (
    <section className={`analytics-panel ${className}`}>
      <header className="analytics-panel-heading">
        <div>
          <h2>{title}</h2>
          {subtitle && <p>{subtitle}</p>}
        </div>
      </header>
      {children}
    </section>
  );
}

export function AnalyticsState({
  loading,
  error,
  empty,
}: {
  loading: boolean;
  error: string | null;
  empty?: boolean;
}) {
  if (loading) {
    return (
      <div className="analytics-state" role="status">
        <LoaderCircle size={18} className="analytics-spinner" />
        <span>Loading simulated analytics...</span>
      </div>
    );
  }
  if (error) {
    return (
      <div className="analytics-state analytics-state--error" role="alert">
        <AlertCircle size={18} />
        <span>{error}</span>
      </div>
    );
  }
  if (empty) {
    return (
      <div className="analytics-state">
        <Anchor size={18} />
        <span>No recorded activity is available for this selection.</span>
      </div>
    );
  }
  return null;
}

export function formatPercentChange(value: number | null): string {
  if (value === null) return "No comparable baseline";
  return `${value > 0 ? "+" : ""}${value}%`;
}
