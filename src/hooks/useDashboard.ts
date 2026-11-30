import { useEffect, useMemo, useState } from "react";
import { offlineDemoData } from "../services/offlineDemoData";
import { portsafeApi } from "../services/portsafeApi";
import type {
  ConnectionMode,
  DashboardPage,
  PortStatistics,
} from "../types/vessel";
import { ports as demoPorts } from "../data/ports";

export function useDashboard() {
  const [activePage, setActivePage] = useState<DashboardPage>("Overview");
  const [selectedPortId, setSelectedPortId] = useState(demoPorts[0].id);
  const [focusedVesselId, setFocusedVesselId] = useState<string | null>(null);
  const [ports, setPorts] = useState(offlineDemoData.ports);
  const [vessels, setVessels] = useState(offlineDemoData.vessels);
  const [statistics, setStatistics] = useState<PortStatistics>(
    offlineDemoData.statistics[demoPorts[0].id],
  );
  const [connectionMode, setConnectionMode] = useState<ConnectionMode>("connecting");
  const [apiError, setApiError] = useState<string | null>(null);
  const [loading, setLoading] = useState(true);

  const selectedPort = ports.find((port) => port.id === selectedPortId)
    ?? ports[0]
    ?? demoPorts[0];
  const selectedVessel = useMemo(
    () => vessels.find((vessel) => vessel.id === focusedVesselId) ?? null,
    [focusedVesselId, vessels],
  );
  const visibleVessels = useMemo(
    () => vessels.filter((vessel) => vessel.portId === selectedPort.id),
    [selectedPort.id, vessels],
  );

  useEffect(() => {
    let active = true;
    setLoading(true);

    Promise.all([
      portsafeApi.getStatus(),
      portsafeApi.getPorts(),
      portsafeApi.getVessels(),
      portsafeApi.getStatistics(selectedPortId),
    ])
      .then(([, remotePorts, remoteVessels, remoteStatistics]) => {
        if (!active) return;
        setPorts(remotePorts);
        setVessels(remoteVessels);
        setStatistics(remoteStatistics);
        setConnectionMode("api");
        setApiError(null);
      })
      .catch((error: unknown) => {
        if (!active) return;
        setPorts(offlineDemoData.ports);
        setVessels(offlineDemoData.vessels);
        setStatistics(
          offlineDemoData.statistics[selectedPortId]
          ?? offlineDemoData.statistics.halifax,
        );
        setConnectionMode("offline");
        setApiError(
          error instanceof Error ? error.message : "The API request failed.",
        );
      })
      .finally(() => {
        if (active) setLoading(false);
      });

    return () => {
      active = false;
    };
  }, [selectedPortId]);

  return {
    activePage,
    setActivePage,
    ports,
    selectedPort,
    setSelectedPortId,
    focusedVesselId,
    setFocusedVesselId,
    selectedVessel,
    allVessels: vessels,
    visibleVessels,
    statistics,
    connectionMode,
    apiError,
    loading,
  };
}
