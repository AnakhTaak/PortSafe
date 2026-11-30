import type {
  ObservationFrame,
  Port,
  PortStatistics,
  SimulationStatus,
  Vessel,
} from "../types/vessel";
import type {
  AggregateReport,
  ActivityPoint,
  AnalyticsActivity,
  AnalyticsCongestion,
  AnalyticsMetric,
  AnalyticsOverview,
  AnalyticsTurnaround,
  MetricChange,
  VesselTypeDistribution,
} from "../types/analytics";

const apiBaseUrl = (
  import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1"
).replace(/\/+$/, "");

type ApiStatus = {
  status: "operational";
  mode: "simulation";
  dataSource: "mock" | "postgresql";
  simulated: true;
  repositoryMode?: "mock" | "database";
  databaseConnected?: boolean;
};

export class ApiRequestError extends Error {
  constructor(message: string, readonly statusCode?: number) {
    super(message);
    this.name = "ApiRequestError";
  }
}

function isSimulationStatus(value: unknown): value is SimulationStatus {
  return isRecord(value)
    && typeof value.available === "boolean"
    && typeof value.running === "boolean"
    && typeof value.intervalSeconds === "number"
    && (value.lastUpdated === null || typeof value.lastUpdated === "string")
    && (value.lastError === null || typeof value.lastError === "string")
    && value.simulated === true;
}

function isObservationFrame(value: unknown): value is ObservationFrame {
  return isRecord(value)
    && typeof value.recordedAt === "string"
    && Array.isArray(value.vessels)
    && value.vessels.every(isVessel)
    && value.simulated === true;
}

function isVesselStreamMessage(
  value: unknown,
): value is {
  type: "snapshot" | "vessel_update";
  portId: string;
  recordedAt: string | null;
  vessels: Vessel[];
  simulated: true;
} {
  return isRecord(value)
    && (value.type === "snapshot" || value.type === "vessel_update")
    && typeof value.portId === "string"
    && (value.recordedAt === null || typeof value.recordedAt === "string")
    && Array.isArray(value.vessels)
    && value.vessels.every(isVessel)
    && value.simulated === true;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isPosition(value: unknown): value is [number, number] {
  return Array.isArray(value)
    && value.length === 2
    && value.every((coordinate) => typeof coordinate === "number");
}

function isPort(value: unknown): value is Port {
  return isRecord(value)
    && typeof value.id === "string"
    && typeof value.name === "string"
    && typeof value.region === "string"
    && isPosition(value.position)
    && typeof value.zoom === "number";
}

function isVessel(value: unknown): value is Vessel {
  return isRecord(value)
    && typeof value.id === "string"
    && typeof value.name === "string"
    && ["Container", "Cargo", "Tanker", "Passenger", "Other"].includes(String(value.type))
    && isPosition(value.position)
    && typeof value.heading === "number"
    && typeof value.speedKnots === "number"
    && typeof value.destination === "string"
    && typeof value.estimatedArrival === "string"
    && ["Under way", "At anchor", "Moored"].includes(String(value.status))
    && typeof value.portId === "string";
}

function isPortStatistics(value: unknown): value is PortStatistics {
  return isRecord(value)
    && typeof value.portId === "string"
    && typeof value.activeVessels === "number"
    && typeof value.arrivalsToday === "number"
    && typeof value.departuresToday === "number"
    && typeof value.averageTurnaroundHours === "number"
    && value.simulated === true;
}

function isApiStatus(value: unknown): value is ApiStatus {
  return isRecord(value)
    && value.status === "operational"
    && value.mode === "simulation"
    && ["mock", "postgresql"].includes(String(value.dataSource))
    && (
      value.dataSource !== "postgresql"
      || (value.repositoryMode === "database" && value.databaseConnected === true)
    )
    && value.simulated === true;
}

function isDateString(value: unknown): value is string {
  return typeof value === "string" && /^\d{4}-\d{2}-\d{2}$/.test(value);
}

function isNullableNumber(value: unknown): value is number | null {
  return value === null || typeof value === "number";
}

function isAnalyticsMetric(value: unknown): value is AnalyticsMetric {
  return isRecord(value)
    && isNullableNumber(value.value)
    && typeof value.unit === "string"
    && typeof value.sampleCount === "number"
    && typeof value.sufficientData === "boolean"
    && (value.note === null || typeof value.note === "string");
}

function isMetricChange(value: unknown): value is MetricChange {
  return isRecord(value)
    && isNullableNumber(value.previousValue)
    && isNullableNumber(value.percentChange)
    && typeof value.sufficientData === "boolean"
    && (value.note === null || typeof value.note === "string");
}

function isAnalyticsOverview(value: unknown): value is AnalyticsOverview {
  return isRecord(value)
    && typeof value.portId === "string"
    && isDateString(value.startDate)
    && isDateString(value.endDate)
    && typeof value.generatedAt === "string"
    && ["mock", "postgresql"].includes(String(value.dataSource))
    && isAnalyticsMetric(value.vesselsObserved)
    && isAnalyticsMetric(value.positionObservations)
    && isAnalyticsMetric(value.arrivals)
    && isAnalyticsMetric(value.departures)
    && isAnalyticsMetric(value.averageTurnaroundHours)
    && isAnalyticsMetric(value.congestionIndex)
    && isRecord(value.periodComparison)
    && isDateString(value.periodComparison.previousStartDate)
    && isDateString(value.periodComparison.previousEndDate)
    && isMetricChange(value.periodComparison.vesselsObserved)
    && isMetricChange(value.periodComparison.arrivals)
    && isMetricChange(value.periodComparison.departures)
    && value.simulated === true;
}

function isActivityPoint(value: unknown): value is ActivityPoint {
  return isRecord(value)
    && isDateString(value.date)
    && isNullableNumber(value.vesselsObserved)
    && isNullableNumber(value.positionObservations)
    && isNullableNumber(value.arrivals)
    && isNullableNumber(value.departures)
    && isNullableNumber(value.activeVessels)
    && isNullableNumber(value.averageTurnaroundHours);
}

function isAnalyticsActivity(value: unknown): value is AnalyticsActivity {
  return isRecord(value)
    && typeof value.portId === "string"
    && isDateString(value.startDate)
    && isDateString(value.endDate)
    && ["mock", "postgresql"].includes(String(value.dataSource))
    && Array.isArray(value.points)
    && value.points.every(isActivityPoint)
    && typeof value.sufficientData === "boolean"
    && value.simulated === true;
}

function isVesselTypeDistribution(value: unknown): value is VesselTypeDistribution {
  return isRecord(value)
    && typeof value.portId === "string"
    && isDateString(value.startDate)
    && isDateString(value.endDate)
    && ["mock", "postgresql"].includes(String(value.dataSource))
    && typeof value.totalVessels === "number"
    && Array.isArray(value.items)
    && value.items.every((item) =>
      isRecord(item)
      && ["Container", "Cargo", "Tanker", "Passenger", "Other"].includes(String(item.vesselType))
      && typeof item.vesselCount === "number"
      && typeof item.sharePercent === "number"
    )
    && typeof value.sufficientData === "boolean"
    && value.simulated === true;
}

function isAnalyticsTurnaround(value: unknown): value is AnalyticsTurnaround {
  return isRecord(value)
    && typeof value.portId === "string"
    && isDateString(value.startDate)
    && isDateString(value.endDate)
    && ["mock", "postgresql"].includes(String(value.dataSource))
    && isAnalyticsMetric(value.averageTurnaroundHours)
    && typeof value.sufficientData === "boolean"
    && value.simulated === true;
}

function isAnalyticsCongestion(value: unknown): value is AnalyticsCongestion {
  return isRecord(value)
    && typeof value.portId === "string"
    && isDateString(value.startDate)
    && isDateString(value.endDate)
    && ["mock", "postgresql"].includes(String(value.dataSource))
    && isAnalyticsMetric(value.congestionIndex)
    && typeof value.definition === "string"
    && typeof value.sufficientData === "boolean"
    && value.simulated === true;
}

function isAggregateReport(value: unknown): value is AggregateReport {
  return isRecord(value)
    && isAnalyticsOverview(value.overview)
    && isAnalyticsActivity(value.activity)
    && isVesselTypeDistribution(value.vesselTypes)
    && isAnalyticsTurnaround(value.turnaround)
    && isAnalyticsCongestion(value.congestion)
    && value.simulated === true;
}

function analyticsPath(
  endpoint: string,
  portId: string,
  startDate: string,
  endDate: string,
): string {
  const query = new URLSearchParams({
    port_id: portId,
    start_date: startDate,
    end_date: endDate,
  });
  return `/analytics/${endpoint}?${query.toString()}`;
}

async function requestJson(
  path: string,
  method: "GET" | "POST" = "GET",
): Promise<unknown> {
  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
      method,
      headers: { Accept: "application/json" },
      signal: AbortSignal.timeout(8000),
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Network request failed";
    throw new ApiRequestError(`PortSafe API is unavailable: ${message}`);
  }

  let body: unknown;
  try {
    body = await response.json();
  } catch {
    throw new ApiRequestError("PortSafe API returned an invalid JSON response", response.status);
  }

  if (!response.ok) {
    const errorMessage = isRecord(body)
      && isRecord(body.error)
      && typeof body.error.message === "string"
      ? body.error.message
      : `PortSafe API request failed with status ${response.status}`;
    throw new ApiRequestError(errorMessage, response.status);
  }
  return body;
}

async function requestData<T>(
  path: string,
  isExpectedData: (value: unknown) => value is T,
): Promise<T> {
  const body = await requestJson(path);
  if (
    !isRecord(body)
    || body.simulated !== true
    || !isExpectedData(body.data)
  ) {
    throw new ApiRequestError("PortSafe API returned data with an invalid schema");
  }
  return body.data;
}

async function requestCsv(path: string): Promise<Blob> {
  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
      headers: { Accept: "text/csv" },
      signal: AbortSignal.timeout(8000),
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Network request failed";
    throw new ApiRequestError(`PortSafe API is unavailable: ${message}`);
  }

  if (!response.ok) {
    let message = `PortSafe API request failed with status ${response.status}`;
    try {
      const body: unknown = await response.json();
      if (
        isRecord(body)
        && isRecord(body.error)
        && typeof body.error.message === "string"
      ) {
        message = body.error.message;
      }
    } catch {
      throw new ApiRequestError(message, response.status);
    }
    throw new ApiRequestError(message, response.status);
  }
  if (
    response.headers.get("x-portsafe-simulated") !== "true"
    || !response.headers.get("content-type")?.includes("text/csv")
  ) {
    throw new ApiRequestError("PortSafe API returned an invalid simulated report");
  }
  return response.blob();
}

export const portsafeApi = {
  getStatus: () => requestJson("/status").then((value) => {
    if (!isApiStatus(value)) {
      throw new ApiRequestError("PortSafe API returned an invalid status response");
    }
    return value;
  }),

  getPorts: () => requestData(
    "/ports",
    (value): value is Port[] => Array.isArray(value) && value.every(isPort),
  ),

  getVessels: () => requestData(
    "/vessels",
    (value): value is Vessel[] => Array.isArray(value) && value.every(isVessel),
  ),

  getVesselsForPort: (portId: string) => requestData(
    `/vessels?port_id=${encodeURIComponent(portId)}`,
    (value): value is Vessel[] => Array.isArray(value) && value.every(isVessel),
  ),

  getStatistics: (portId: string) => requestData(
    `/statistics?port_id=${encodeURIComponent(portId)}`,
    isPortStatistics,
  ),

  getSimulationStatus: () => requestJson("/simulation/status").then((value) => {
    if (!isSimulationStatus(value)) {
      throw new ApiRequestError("PortSafe API returned an invalid simulation status");
    }
    return value;
  }),

  startSimulation: () => requestJson("/simulation/start", "POST").then((value) => {
    if (!isSimulationStatus(value)) {
      throw new ApiRequestError("PortSafe API returned an invalid simulation status");
    }
    return value;
  }),

  pauseSimulation: () => requestJson("/simulation/pause", "POST").then((value) => {
    if (!isSimulationStatus(value)) {
      throw new ApiRequestError("PortSafe API returned an invalid simulation status");
    }
    return value;
  }),

  resetSimulation: () => requestJson("/simulation/reset", "POST").then((value) => {
    if (!isSimulationStatus(value)) {
      throw new ApiRequestError("PortSafe API returned an invalid simulation status");
    }
    return value;
  }),

  getVesselHistory: (portId: string, limit = 2_000) => requestData(
    `/vessels/history?port_id=${encodeURIComponent(portId)}&limit=${limit}`,
    (value): value is ObservationFrame[] =>
      Array.isArray(value) && value.every(isObservationFrame),
  ),

  getAnalyticsOverview: (portId: string, startDate: string, endDate: string) =>
    requestData(
      analyticsPath("overview", portId, startDate, endDate),
      isAnalyticsOverview,
    ),

  getAnalyticsActivity: (portId: string, startDate: string, endDate: string) =>
    requestData(
      analyticsPath("activity", portId, startDate, endDate),
      isAnalyticsActivity,
    ),

  getVesselTypeDistribution: (
    portId: string,
    startDate: string,
    endDate: string,
  ) => requestData(
    analyticsPath("vessel-types", portId, startDate, endDate),
    isVesselTypeDistribution,
  ),

  getAnalyticsTurnaround: (
    portId: string,
    startDate: string,
    endDate: string,
  ) => requestData(
    analyticsPath("turnaround", portId, startDate, endDate),
    isAnalyticsTurnaround,
  ),

  getAnalyticsCongestion: (
    portId: string,
    startDate: string,
    endDate: string,
  ) => requestData(
    analyticsPath("congestion", portId, startDate, endDate),
    isAnalyticsCongestion,
  ),

  getAggregateReport: (portId: string, startDate: string, endDate: string) =>
    requestData(
      analyticsPath("report", portId, startDate, endDate),
      isAggregateReport,
    ),

  downloadAggregateReport: (
    portId: string,
    startDate: string,
    endDate: string,
  ) => requestCsv(analyticsPath("report.csv", portId, startDate, endDate)),

  getVesselSocketUrl: (portId: string) => {
    const url = new URL(`${apiBaseUrl}/ws/vessels`);
    url.protocol = url.protocol === "https:" ? "wss:" : "ws:";
    url.searchParams.set("port_id", portId);
    return url.toString();
  },

  parseVesselStreamMessage: (value: unknown) =>
    isVesselStreamMessage(value) ? value : null,
};
