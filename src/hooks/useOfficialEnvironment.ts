import { useEffect, useState } from "react";
import { environmentalApi } from "../services/environmentalApi";
import type {
  AggregateTrafficData,
  OfficialProviderStatus,
  OfficialTideData,
  OfficialWeatherData,
} from "../types/environmental";

type State = {
  weather: OfficialWeatherData | null;
  tides: OfficialTideData | null;
  traffic: AggregateTrafficData | null;
  providers: OfficialProviderStatus[];
  generatedAt: string | null;
  loading: boolean;
  error: string | null;
};

const initialState: State = {
  weather: null,
  tides: null,
  traffic: null,
  providers: [],
  generatedAt: null,
  loading: false,
  error: null,
};

export function useOfficialEnvironment(
  portId: string,
  enabled: boolean,
  days = 7,
) {
  const [state, setState] = useState<State>(initialState);
  const [refreshKey, setRefreshKey] = useState(0);

  useEffect(() => {
    if (!enabled) return;
    const interval = window.setInterval(
      () => setRefreshKey((key) => key + 1),
      60_000,
    );
    return () => window.clearInterval(interval);
  }, [enabled, portId]);

  useEffect(() => {
    if (!enabled) {
      setState(initialState);
      return;
    }

    let active = true;
    setState((current) => ({ ...current, loading: true, error: null }));

    void Promise.allSettled([
      environmentalApi.getWeather(portId),
      environmentalApi.getTides(portId, days),
      environmentalApi.getTraffic(portId),
    ]).then(([weatherResult, tideResult, trafficResult]) => {
      if (!active) return;
      const weather = weatherResult.status === "fulfilled"
        ? weatherResult.value
        : null;
      const tides = tideResult.status === "fulfilled"
        ? tideResult.value
        : null;
      const traffic = trafficResult.status === "fulfilled"
        ? trafficResult.value
        : null;
      const errors = [weatherResult, tideResult, trafficResult]
        .filter((result) => result.status === "rejected")
        .map((result) => (
          result.status === "rejected" && result.reason instanceof Error
            ? result.reason.message
            : "An official data request failed."
        ));
      setState({
        weather: weather?.data ?? null,
        tides: tides?.data ?? null,
        providers: [
          ...(weather?.providerStatus ?? []),
          ...(tides?.providerStatus ?? []),
          ...(traffic?.providerStatus ?? []),
        ],
        generatedAt: [weather?.generatedAt, tides?.generatedAt, traffic?.generatedAt]
          .filter((value): value is string => value !== undefined)
          .sort()
          .at(-1) ?? null,
        loading: false,
        error: errors.length ? errors.join(" ") : null,
        traffic: traffic?.data ?? null,
      });
    });

    return () => {
      active = false;
    };
  }, [days, enabled, portId, refreshKey]);

  return {
    ...state,
    refresh: () => setRefreshKey((key) => key + 1),
  };
}
