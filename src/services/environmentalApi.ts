import type {
  AggregateTrafficData,
  OfficialDataEnvelope,
  OfficialProviderStatus,
  OfficialTideData,
  OfficialWeatherData,
} from "../types/environmental";

const apiBaseUrl = (
  import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000/api/v1"
).replace(/\/+$/, "");

export class OfficialDataRequestError extends Error {
  constructor(message: string, readonly statusCode?: number) {
    super(message);
    this.name = "OfficialDataRequestError";
  }
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

function isProviderStatus(value: unknown): value is OfficialProviderStatus {
  return isRecord(value)
    && typeof value.providerId === "string"
    && typeof value.name === "string"
    && ["not_checked", "available", "partial", "stale", "unavailable"].includes(
      String(value.status),
    )
    && typeof value.attribution === "string"
    && typeof value.sourceUrl === "string"
    && value.simulated === false;
}

function isWeatherData(value: unknown): value is OfficialWeatherData {
  return isRecord(value)
    && typeof value.portId === "string"
    && ["available", "partial", "stale", "unavailable"].includes(
      String(value.availability),
    )
    && typeof value.retrievedAt === "string"
    && Array.isArray(value.forecast)
    && (value.current === null || isRecord(value.current))
    && (value.marine === null || isRecord(value.marine))
    && typeof value.attribution === "string"
    && typeof value.sourceUrl === "string"
    && value.simulated === false;
}

function isTideData(value: unknown): value is OfficialTideData {
  return isRecord(value)
    && typeof value.portId === "string"
    && ["available", "partial", "stale", "unavailable"].includes(
      String(value.availability),
    )
    && typeof value.stationName === "string"
    && typeof value.stationCode === "string"
    && typeof value.stationId === "string"
    && typeof value.rangeDays === "number"
    && Array.isArray(value.observations)
    && Array.isArray(value.predictions)
    && Array.isArray(value.highLowPredictions)
    && typeof value.attribution === "string"
    && typeof value.sourceUrl === "string"
    && value.units === "m"
    && value.simulated === false;
}

function isAggregateTrafficData(value: unknown): value is AggregateTrafficData {
  return isRecord(value)
    && typeof value.portId === "string"
    && ["available", "partial", "stale", "unavailable"].includes(
      String(value.availability),
    )
    && typeof value.retrievedAt === "string"
    && typeof value.attribution === "string"
    && typeof value.sourceUrl === "string"
    && typeof value.note === "string"
    && value.simulated === false;
}

async function requestOfficial<T>(
  path: string,
  isExpectedData: (value: unknown) => value is T,
): Promise<OfficialDataEnvelope<T>> {
  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
      headers: { Accept: "application/json" },
      signal: AbortSignal.timeout(40_000),
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Network request failed";
    throw new OfficialDataRequestError(
      `Official Canadian data services are unavailable: ${message}`,
    );
  }

  let body: unknown;
  try {
    body = await response.json();
  } catch {
    throw new OfficialDataRequestError(
      "PortSafe returned an invalid official-data response.",
      response.status,
    );
  }

  if (!response.ok) {
    const message = isRecord(body)
      && isRecord(body.error)
      && typeof body.error.message === "string"
      ? body.error.message
      : `PortSafe official-data request failed with status ${response.status}`;
    throw new OfficialDataRequestError(message, response.status);
  }

  if (
    !isRecord(body)
    || body.dataMode !== "official"
    || body.simulated !== false
    || typeof body.generatedAt !== "string"
    || !Array.isArray(body.providerStatus)
    || !body.providerStatus.every(isProviderStatus)
    || !isExpectedData(body.data)
  ) {
    throw new OfficialDataRequestError(
      "PortSafe returned data that did not match the official-data contract.",
      response.status,
    );
  }
  return body as OfficialDataEnvelope<T>;
}

async function requestOfficialCsv(path: string): Promise<Blob> {
  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
      headers: { Accept: "text/csv" },
      signal: AbortSignal.timeout(40_000),
    });
  } catch (error) {
    const message = error instanceof Error ? error.message : "Network request failed";
    throw new OfficialDataRequestError(
      `Official Canadian data services are unavailable: ${message}`,
    );
  }
  if (!response.ok) {
    throw new OfficialDataRequestError(
      `Official report export failed with status ${response.status}`,
      response.status,
    );
  }
  if (
    response.headers.get("x-portsafe-simulated") !== "false"
    || response.headers.get("x-portsafe-data-mode") !== "official"
    || !response.headers.get("content-type")?.includes("text/csv")
  ) {
    throw new OfficialDataRequestError(
      "PortSafe returned a report with an invalid official-data attribution.",
      response.status,
    );
  }
  return response.blob();
}

export const environmentalApi = {
  getWeather: (portId: string) =>
    requestOfficial(
      `/environmental/weather/${encodeURIComponent(portId)}`,
      isWeatherData,
    ),

  getTides: (portId: string, days = 7) =>
    requestOfficial(
      `/environmental/tides/${encodeURIComponent(portId)}?days=${days}`,
      isTideData,
    ),

  getProviderStatus: () =>
    requestOfficial(
      "/environmental/providers/status",
      (value): value is OfficialProviderStatus[] =>
        Array.isArray(value) && value.every(isProviderStatus),
    ),

  getTraffic: (portId: string) =>
    requestOfficial(
      `/environmental/traffic/${encodeURIComponent(portId)}`,
      isAggregateTrafficData,
    ),

  downloadReport: (portId: string, days = 7) => {
    const query = new URLSearchParams({
      port_id: portId,
      days: String(days),
    });
    return requestOfficialCsv(`/environmental/report.csv?${query.toString()}`);
  },
};
