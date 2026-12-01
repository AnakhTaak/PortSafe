import { useMemo } from "react";
import {
  CartesianGrid,
  Line,
  LineChart,
  ResponsiveContainer,
  Tooltip,
  XAxis,
  YAxis,
} from "recharts";
import { AlertTriangle, ExternalLink, LoaderCircle, RefreshCw } from "lucide-react";
import type { useOfficialEnvironment } from "../../hooks/useOfficialEnvironment";
import type {
  OfficialProviderStatus,
  WaterLevelPoint,
} from "../../types/environmental";

type EnvironmentState = ReturnType<typeof useOfficialEnvironment>;

const tooltipStyle = {
  background: "#0D1928",
  border: "1px solid #2A3D52",
  borderRadius: 6,
  color: "#E8F0F7",
  fontSize: 11,
};

function displayNumber(value: number | null | undefined, unit: string): string {
  return value === null || value === undefined
    ? "—"
    : `${value.toLocaleString(undefined, { maximumFractionDigits: 1 })}${unit}`;
}

function formatTime(value: string | null | undefined): string {
  if (!value) return "Not reported";
  const timestamp = new Date(value);
  if (Number.isNaN(timestamp.getTime())) return "Timestamp unavailable";
  return timestamp.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "2-digit",
    minute: "2-digit",
    timeZone: "UTC",
    timeZoneName: "short",
  });
}

function providerStatusLabel(status: OfficialProviderStatus["status"]): string {
  switch (status) {
    case "available":
      return "AVAILABLE";
    case "partial":
      return "PARTIAL";
    case "stale":
      return "STALE";
    case "unavailable":
      return "UNAVAILABLE";
    case "not_checked":
      return "NOT CHECKED";
  }
}

function providerStatusClass(status: OfficialProviderStatus["status"]): string {
  return `official-status official-status--${status.replace("_", "-")}`;
}

function chartRows(
  observations: WaterLevelPoint[],
  predictions: WaterLevelPoint[],
  extremes: WaterLevelPoint[],
) {
  const points = new Map<string, {
    time: string;
    observed?: number;
    predicted?: number;
    highLow?: number;
  }>();
  const addPoints = (
    source: WaterLevelPoint[],
    key: "observed" | "predicted" | "highLow",
  ) => {
    for (const point of source) {
      const current = points.get(point.eventAt) ?? { time: point.eventAt };
      current[key] = point.valueMetres;
      points.set(point.eventAt, current);
    }
  };
  addPoints(observations, "observed");
  addPoints(predictions, "predicted");
  addPoints(extremes, "highLow");
  return [...points.values()].sort(
    (first, second) => first.time.localeCompare(second.time),
  );
}

export function OfficialEnvironmentPanel({
  state,
}: {
  state: EnvironmentState;
}) {
  const weather = state.weather;
  const tides = state.tides;
  const traffic = state.traffic;
  const rows = useMemo(
    () => chartRows(
      tides?.observations ?? [],
      tides?.predictions ?? [],
      tides?.highLowPredictions ?? [],
    ),
    [tides],
  );
  const current = weather?.current;

  return (
    <div className="official-environment">
      {state.loading && (
        <div className="official-load-state" role="status">
          <LoaderCircle size={16} className="analytics-spinner" />
          <span>Loading attributed ECCC and DFO observations...</span>
        </div>
      )}
      {state.error && (
        <div className="official-inline-error" role="alert">
          <AlertTriangle size={15} />
          <span>{state.error}</span>
          <button type="button" onClick={state.refresh} aria-label="Retry official data request">
            <RefreshCw size={14} />
          </button>
        </div>
      )}

      <section className="official-provider-row" aria-label="Official provider status">
        {state.providers.map((provider) => (
          <article className="official-provider-chip" key={provider.providerId}>
            <div>
              <span>{provider.name}</span>
              <strong className={providerStatusClass(provider.status)}>
                {providerStatusLabel(provider.status)}
              </strong>
            </div>
            <small>
              {provider.ageSeconds === null
                ? provider.message ?? "Freshness not yet reported"
                : `Source observation ${Math.floor(provider.ageSeconds / 60)} min ago`}
            </small>
          </article>
        ))}
        {state.generatedAt && (
          <span className="official-generated-at">
            Retrieved {formatTime(state.generatedAt)}
          </span>
        )}
      </section>

      <div className="official-environment-grid">
        <section className="analytics-panel official-traffic-panel">
          <header className="analytics-panel-heading">
            <div>
              <h2>Current commercial traffic</h2>
              <p>
                {traffic?.latestObservationAt
                  ? `Latest provider observation ${formatTime(traffic.latestObservationAt)}`
                  : "Aggregate port-area AIS indicator"}
              </p>
            </div>
            {traffic?.availability && (
              <span className={providerStatusClass(traffic.availability)}>
                {providerStatusLabel(traffic.availability)}
              </span>
            )}
          </header>
          {traffic?.message && (
            <p className="official-data-message">{traffic.message}</p>
          )}
          <div className="official-weather-metrics">
            <div><span>COMMERCIAL</span><strong>{displayNumber(traffic?.commercialVessels, "")}</strong></div>
            <div><span>CARGO</span><strong>{displayNumber(traffic?.cargoVessels, "")}</strong></div>
            <div><span>TANKER</span><strong>{displayNumber(traffic?.tankerVessels, "")}</strong></div>
            <div><span>PASSENGER</span><strong>{displayNumber(traffic?.passengerVessels, "")}</strong></div>
            <div><span>UNDERWAY</span><strong>{displayNumber(traffic?.underwayVessels, "")}</strong></div>
            <div><span>ANCHOR/MOORED</span><strong>{displayNumber(traffic?.anchoredOrMooredVessels, "")}</strong></div>
          </div>
          <p className="official-empty">
            {traffic?.note ?? "No licensed aggregate traffic provider is configured."}
          </p>
          <SourceAttribution
            attribution={traffic?.attribution ?? "Data: AISHub contributors"}
            sourceUrl={traffic?.sourceUrl ?? "https://www.aishub.net"}
          />
        </section>

        <section className="analytics-panel official-weather-panel">
          <header className="analytics-panel-heading">
            <div>
              <h2>Current local conditions</h2>
              <p>
                {current
                  ? `${current.stationName}${current.distanceKm === null ? "" : ` · ${current.distanceKm.toFixed(1)} km from port`}`
                  : "No current observation from the selected area"}
                {current && ` · observed ${formatTime(current.observedAt)}`}
              </p>
            </div>
            {weather?.availability && (
              <span className={providerStatusClass(weather.availability)}>
                {providerStatusLabel(weather.availability)}
              </span>
            )}
          </header>
          {weather?.message && (
            <p className="official-data-message">{weather.message}</p>
          )}
          <div className="official-weather-metrics">
            <div><span>TEMPERATURE</span><strong>{displayNumber(current?.temperatureC, "°C")}</strong></div>
            <div>
              <span>WIND</span>
              <strong>
                {current?.windDirection ?? "—"}
                {current?.windSpeedKmh === null || current?.windSpeedKmh === undefined
                  ? ""
                  : ` · ${displayNumber(current.windSpeedKmh, " km/h")}`}
              </strong>
            </div>
            <div><span>GUST</span><strong>{displayNumber(current?.windGustKmh, " km/h")}</strong></div>
            <div><span>PRESSURE</span><strong>{displayNumber(current?.pressureKpa, " kPa")}</strong></div>
            <div><span>HUMIDITY</span><strong>{displayNumber(current?.humidityPercent, "%")}</strong></div>
            <div><span>CONDITION</span><strong>{current?.condition ?? "—"}</strong></div>
          </div>
          <SourceAttribution
            attribution={weather?.attribution ?? "Environment and Climate Change Canada"}
            sourceUrl={weather?.sourceUrl ?? "https://api.weather.gc.ca"}
          />
        </section>

        <section className="analytics-panel official-marine-panel">
          <header className="analytics-panel-heading">
            <div>
              <h2>Marine forecast</h2>
              <p>
                {weather?.marine
                  ? `${weather.marine.areaName} · issued ${formatTime(weather.marine.issuedAt)}`
                  : "Official marine forecast area"}
              </p>
            </div>
          </header>
          {weather?.marine ? (
            <>
              {weather.marine.wind.length ? (
                <ul className="official-forecast-list">
                  {weather.marine.wind.map((item, index) => (
                    <li key={`${item.areaName}-${index}`}>
                      <span>{item.areaName}</span>
                      <strong>{item.forecast}</strong>
                      {item.period && <small>{item.period}</small>}
                    </li>
                  ))}
                </ul>
              ) : (
                <p className="official-empty">No marine wind forecast was published.</p>
              )}
              {weather.marine.waveSummary && (
                <div className="official-wave-summary">
                  <span>WAVE OUTLOOK · {formatTime(weather.marine.waveIssuedAt)}</span>
                  <p>{weather.marine.waveSummary}</p>
                </div>
              )}
              {weather.marine.warnings.length > 0 && (
                <div className="official-warning-list" aria-label="Official marine warnings">
                  {weather.marine.warnings.map((warning, index) => (
                    <p key={`${warning.areaName}-${warning.name}-${index}`}>
                      <AlertTriangle size={13} />
                      <span>{warning.areaName}: <strong>{warning.name}</strong> · {warning.status}</span>
                    </p>
                  ))}
                </div>
              )}
            </>
          ) : (
            <p className="official-empty">Marine forecast unavailable for this port.</p>
          )}
        </section>

        <section className="analytics-panel official-tides-panel">
          <header className="analytics-panel-heading">
            <div>
              <h2>Water levels &amp; tide predictions</h2>
              <p>
                {tides
                  ? `${tides.stationName} · station ${tides.stationCode} · ${tides.rangeDays}-day range · metres`
                  : "DFO station observations and predictions"}
              </p>
            </div>
            {tides?.availability && (
              <span className={providerStatusClass(tides.availability)}>
                {providerStatusLabel(tides.availability)}
              </span>
            )}
          </header>
          {tides?.message && (
            <p className="official-data-message">{tides.message}</p>
          )}
          {rows.length ? (
            <div className="official-tide-chart">
              <ResponsiveContainer width="100%" height="100%">
                <LineChart data={rows} margin={{ top: 8, right: 12, bottom: 4, left: -12 }}>
                  <CartesianGrid stroke="#243449" strokeDasharray="3 5" vertical={false} />
                  <XAxis
                    dataKey="time"
                    tickFormatter={(value: string) => new Date(value).toLocaleString(undefined, {
                      month: "short",
                      day: "numeric",
                      hour: "2-digit",
                      timeZone: "UTC",
                    })}
                    stroke="#718198"
                    tick={{ fontSize: 9 }}
                    minTickGap={30}
                  />
                  <YAxis stroke="#718198" tick={{ fontSize: 10 }} unit=" m" />
                  <Tooltip
                    contentStyle={tooltipStyle}
                    labelFormatter={(value) => formatTime(String(value))}
                    formatter={(value) => [`${Number(value).toFixed(2)} m`]}
                  />
                  <Line type="monotone" dataKey="observed" name="Observed" stroke="#10B981" strokeWidth={2} dot={false} connectNulls={false} />
                  <Line type="monotone" dataKey="predicted" name="Predicted" stroke="#00D4FF" strokeWidth={1.8} dot={false} connectNulls={false} />
                  <Line type="linear" dataKey="highLow" name="High/low predictions" stroke="#A78BFA" strokeWidth={1.5} dot={{ r: 2 }} connectNulls={false} />
                </LineChart>
              </ResponsiveContainer>
            </div>
          ) : (
            <p className="official-empty">
              {tides?.availability === "unavailable"
                ? "No official water-level series is available right now."
                : "No water-level records are available for this range."}
            </p>
          )}
          {tides && (
            <div className="official-tide-legend" aria-label="Water level source series">
              <span><i className="legend-observed" />Observed</span>
              <span><i className="legend-predicted" />Predicted</span>
              <span><i className="legend-high-low" />High/low predictions</span>
              <small>Latest observation {formatTime(tides.latestObservationAt)}</small>
            </div>
          )}
          <SourceAttribution
            attribution={tides?.attribution ?? "Fisheries and Oceans Canada"}
            sourceUrl={tides?.sourceUrl ?? "https://api-iwls.dfo-mpo.gc.ca/v3/api-docs/v1"}
          />
        </section>

        {weather?.forecast.length ? (
          <section className="analytics-panel official-forecast-panel">
            <header className="analytics-panel-heading">
              <div>
                <h2>Local forecast</h2>
                <p>Official forecast periods published for the nearest forecast point</p>
              </div>
            </header>
            <div className="official-period-grid">
              {weather.forecast.map((period, index) => (
                <article key={`${period.period}-${index}`}>
                  <strong>{period.period}</strong>
                  <span>
                    {displayNumber(period.temperatureHighC, "°")}
                    {period.temperatureLowC === null
                      ? ""
                      : ` / ${displayNumber(period.temperatureLowC, "°")}`}
                  </span>
                  {period.summary && <p>{period.summary}</p>}
                  {period.wind && <small>Wind {period.wind}</small>}
                  {period.precipitation && <small>{period.precipitation}</small>}
                </article>
              ))}
            </div>
          </section>
        ) : null}
      </div>
    </div>
  );
}

function SourceAttribution({
  attribution,
  sourceUrl,
}: {
  attribution: string;
  sourceUrl: string;
}) {
  return (
    <p className="official-attribution">
      {attribution}
      <a href={sourceUrl} target="_blank" rel="noreferrer" aria-label="Open official source documentation">
        Source <ExternalLink size={11} />
      </a>
    </p>
  );
}
