import { useEffect, useState } from "react";
import { portsafeApi } from "../services/portsafeApi";
import type { Vessel, VesselStreamMode } from "../types/vessel";

type Props = {
  portId: string;
  enabled: boolean;
  onVessels: (portId: string, vessels: Vessel[]) => void;
};

export function useVesselStream({ portId, enabled, onVessels }: Props) {
  const [mode, setMode] = useState<VesselStreamMode>("connecting");
  const [lastUpdated, setLastUpdated] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!enabled) {
      setMode("disconnected");
      return;
    }

    let active = true;
    let socket: WebSocket | null = null;
    let reconnectTimer: number | undefined;
    let fallbackTimer: number | undefined;
    let reconnectDelay = 1_000;

    const receiveVessels = (
      updatePortId: string,
      vessels: Vessel[],
      recordedAt: string | null,
    ) => {
      if (!active) return;
      onVessels(updatePortId, vessels);
      setLastUpdated(recordedAt);
      setError(null);
    };

    const loadRestFallback = async () => {
      try {
        const [vessels, status] = await Promise.all([
          portsafeApi.getVesselsForPort(portId),
          portsafeApi.getSimulationStatus(),
        ]);
        receiveVessels(portId, vessels, status.lastUpdated);
      } catch (requestError) {
        if (active) {
          setError(
            requestError instanceof Error
              ? requestError.message
              : "Could not refresh simulated vessel positions.",
          );
        }
      }
    };

    const startFallback = () => {
      if (fallbackTimer !== undefined) return;
      void loadRestFallback();
      fallbackTimer = window.setInterval(() => {
        void loadRestFallback();
      }, 5_000);
    };

    const stopFallback = () => {
      if (fallbackTimer !== undefined) {
        window.clearInterval(fallbackTimer);
        fallbackTimer = undefined;
      }
    };

    const connect = () => {
      if (!active) return;
      setMode("connecting");
      try {
        socket = new WebSocket(portsafeApi.getVesselSocketUrl(portId));
      } catch (connectionError) {
        setMode("disconnected");
        setError(
          connectionError instanceof Error
            ? connectionError.message
            : "Could not connect to the vessel stream.",
        );
        startFallback();
        reconnectTimer = window.setTimeout(connect, reconnectDelay);
        reconnectDelay = Math.min(reconnectDelay * 2, 30_000);
        return;
      }

      socket.onopen = () => {
        if (!active) return;
        reconnectDelay = 1_000;
        setMode("connected");
        stopFallback();
      };
      socket.onmessage = (event: MessageEvent<string>) => {
        try {
          const message = portsafeApi.parseVesselStreamMessage(
            JSON.parse(event.data) as unknown,
          );
          if (message && message.portId === portId) {
            receiveVessels(message.portId, message.vessels, message.recordedAt);
          }
        } catch {
          if (active) setError("The vessel stream sent an invalid update.");
        }
      };
      socket.onerror = () => socket?.close();
      socket.onclose = () => {
        if (!active) return;
        setMode("disconnected");
        startFallback();
        reconnectTimer = window.setTimeout(connect, reconnectDelay);
        reconnectDelay = Math.min(reconnectDelay * 2, 30_000);
      };
    };

    startFallback();
    connect();

    return () => {
      active = false;
      stopFallback();
      if (reconnectTimer !== undefined) window.clearTimeout(reconnectTimer);
      socket?.close(1000, "Port subscription changed");
    };
  }, [enabled, onVessels, portId]);

  return { mode, lastUpdated, error };
}
