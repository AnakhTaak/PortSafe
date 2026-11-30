import { useCallback, useEffect, useMemo, useState } from "react";
import { offlineDemoData } from "../services/offlineDemoData";
import { portsafeApi } from "../services/portsafeApi";
import type {
  ConnectionMode,
  DashboardPage,
  PortStatistics,
  SimulationStatus,
  Vessel,
} from "../types/vessel";
import { ports as demoPorts } from "../data/ports";
import { useVesselStream } from "./useVesselStream";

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
  const [apiAvailable, setApiAvailable] = useState(false);
  const [simulationStatus, setSimulationStatus] = useState<SimulationStatus | null>(null);
  const [simulationActionError, setSimulationActionError] = useState<string | null>(null);
  const [simulationBusy, setSimulationBusy] = useState(false);

  const receiveVesselUpdate = useCallback((
    portId: string,
    updatedVessels: Vessel[],
  ) => {
    setVessels((current) => [
      ...current.filter((vessel) => vessel.portId !== portId),
      ...updatedVessels,
    ]);
  }, []);

  const stream = useVesselStream({
    portId: selectedPortId,
    enabled: apiAvailable,
    onVessels: receiveVesselUpdate,
  });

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
      portsafeApi.getSimulationStatus(),
    ])
      .then(([, remotePorts, remoteVessels, remoteStatistics, remoteSimulationStatus]) => {
        if (!active) return;
        setPorts(remotePorts);
        setVessels(remoteVessels);
        setStatistics(remoteStatistics);
        setSimulationStatus(remoteSimulationStatus);
        setApiAvailable(true);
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
        setApiAvailable(false);
        setSimulationStatus(null);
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

  useEffect(() => {
    if (!apiAvailable) {
      setConnectionMode(loading ? "connecting" : "offline");
    } else {
      setConnectionMode(stream.mode === "connected" ? "streaming" : "api");
    }
  }, [apiAvailable, loading, stream.mode]);

  const performSimulationAction = useCallback(async (
    action: "start" | "pause" | "reset",
  ) => {
    setSimulationBusy(true);
    setSimulationActionError(null);
    try {
      const status = action === "start"
        ? await portsafeApi.startSimulation()
        : action === "pause"
          ? await portsafeApi.pauseSimulation()
          : await portsafeApi.resetSimulation();
      setSimulationStatus(status);
    } catch (error: unknown) {
      setSimulationActionError(
        error instanceof Error ? error.message : "The simulation action failed.",
      );
    } finally {
      setSimulationBusy(false);
    }
  }, []);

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
    streamError: stream.error,
    lastUpdated: stream.lastUpdated,
    simulationStatus,
    simulationActionError,
    simulationBusy,
    performSimulationAction,
  };
}
