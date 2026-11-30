export type VesselType =
  | "Container"
  | "Cargo"
  | "Tanker"
  | "Passenger"
  | "Other";

export type NavigationStatus =
  | "Under way"
  | "At anchor"
  | "Moored";

export interface Vessel {
  id: string;
  name: string;
  type: VesselType;
  position: [longitude: number, latitude: number];
  heading: number;
  speedKnots: number;
  destination: string;
  estimatedArrival: string;
  status: NavigationStatus;
  portId: string;
}

export type Port = {
  id: string;
  name: string;
  region: string;
  position: [longitude: number, latitude: number];
  zoom: number;
};

export type PortStatistics = {
  portId: string;
  activeVessels: number;
  arrivalsToday: number;
  departuresToday: number;
  averageTurnaroundHours: number;
  simulated: true;
};

export type ConnectionMode = "connecting" | "api" | "streaming" | "offline";

export type VesselStreamMode = "connecting" | "connected" | "disconnected";

export type SimulationStatus = {
  available: boolean;
  running: boolean;
  intervalSeconds: number;
  lastUpdated: string | null;
  lastError: string | null;
  simulated: true;
};

export type ObservationFrame = {
  recordedAt: string;
  vessels: Vessel[];
  simulated: true;
};

export type DashboardPage =
  | "Overview"
  | "Live Traffic"
  | "Port Operations"
  | "Analytics"
  | "Weather"
  | "Reports"
  | "Settings";
