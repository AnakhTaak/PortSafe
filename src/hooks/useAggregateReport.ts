import { useEffect, useState } from "react";
import { portsafeApi } from "../services/portsafeApi";
import type { AggregateReport } from "../types/analytics";

type State = {
  report: AggregateReport | null;
  loading: boolean;
  error: string | null;
};

export function useAggregateReport(
  portId: string,
  startDate: string,
  endDate: string,
) {
  const [state, setState] = useState<State>({
    report: null,
    loading: true,
    error: null,
  });

  useEffect(() => {
    let active = true;
    if (startDate > endDate) {
      setState({
        report: null,
        loading: false,
        error: "Start date must be on or before end date.",
      });
      return () => {
        active = false;
      };
    }

    setState({ report: null, loading: true, error: null });
    portsafeApi.getAggregateReport(portId, startDate, endDate)
      .then((report) => {
        if (active) setState({ report, loading: false, error: null });
      })
      .catch((error: unknown) => {
        if (!active) return;
        setState({
          report: null,
          loading: false,
          error: error instanceof Error ? error.message : "Analytics could not be loaded.",
        });
      });

    return () => {
      active = false;
    };
  }, [portId, startDate, endDate]);

  return state;
}
