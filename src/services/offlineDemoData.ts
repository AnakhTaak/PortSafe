import { ports } from "../data/ports";
import { vessels } from "../data/vessels";
import type { PortStatistics } from "../types/vessel";

const statistics: Record<string, PortStatistics> = {
  halifax: {
    portId: "halifax",
    activeVessels: 24,
    arrivalsToday: 18,
    departuresToday: 12,
    averageTurnaroundHours: 31.6,
    simulated: true,
  },
  "saint-john": {
    portId: "saint-john",
    activeVessels: 8,
    arrivalsToday: 5,
    departuresToday: 4,
    averageTurnaroundHours: 28.1,
    simulated: true,
  },
  vancouver: {
    portId: "vancouver",
    activeVessels: 37,
    arrivalsToday: 22,
    departuresToday: 19,
    averageTurnaroundHours: 34.2,
    simulated: true,
  },
};

export const offlineDemoData = {
  ports,
  vessels,
  statistics,
};
