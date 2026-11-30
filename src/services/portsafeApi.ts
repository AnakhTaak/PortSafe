import type { Port, PortStatistics, Vessel } from "../types/vessel";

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

async function requestJson(path: string): Promise<unknown> {
  let response: Response;
  try {
    response = await fetch(`${apiBaseUrl}${path}`, {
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

  getStatistics: (portId: string) => requestData(
    `/statistics?port_id=${encodeURIComponent(portId)}`,
    isPortStatistics,
  ),
};
