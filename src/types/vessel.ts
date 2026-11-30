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

export type ConnectionMode = "connecting" | "api" | "offline";

export type DashboardPage =
  | "Overview"
  | "Live Traffic"
  | "Port Operations"
  | "Analytics"
  | "Weather"
  | "Reports"
  | "Settings";
