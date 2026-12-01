import { Bell, ChevronDown, UserRound } from "lucide-react";
import type { ConnectionMode, Port, Vessel } from "../../types/vessel";
import type { DataMode } from "../../types/environmental";
import { VesselSearch } from "../ui/VesselSearch";
import { PortSelector } from "../ui/PortSelector";

type Props = {
  selectedPort: Port;
  ports: Port[];
  vessels: Vessel[];
  focusedVessel: Vessel | null;
  connectionMode: ConnectionMode;
  dataMode: DataMode;
  apiError: string | null;
  loading: boolean;
  onPortChange: (portId: string) => void;
  onDataModeChange: (mode: DataMode) => void;
  onFocusVessel: (id: string) => void;
};

export function TopBar({
  selectedPort,
  ports,
  vessels,
  focusedVessel,
  connectionMode,
  dataMode,
  apiError,
  loading,
  onPortChange,
  onDataModeChange,
  onFocusVessel,
}: Props) {
  return (
    <header className="topbar">
      <div className="topbar-primary">
        <VesselSearch
          focusedVesselId={focusedVessel?.id ?? null}
          vessels={vessels}
          onSelect={onFocusVessel}
        />
        <div className="topbar-tools">
          <PortSelector
            ports={ports}
            selectedPort={selectedPort}
            onChange={onPortChange}
          />
          <button
            className={`data-mode-toggle data-mode-toggle--${dataMode}`}
            type="button"
            title={`Data mode: ${dataMode === "simulation" ? "Simulation" : "Official public sources"}. Vessel positions remain simulated in both modes.`}
            aria-label={`Data mode is ${dataMode}. Switch to ${dataMode === "simulation" ? "official public data" : "simulation data"}. Vessel positions remain simulated.`}
            aria-pressed={dataMode === "official"}
            onClick={() => onDataModeChange(
              dataMode === "simulation" ? "official" : "simulation",
            )}
          >
            <span className="data-mode-dot" />
            <span className="data-mode-label--desktop">
              {dataMode === "simulation" ? "SIMULATION" : "OFFICIAL DATA"}
            </span>
            <span className="data-mode-label--mobile">
              {dataMode === "simulation" ? "SIM" : "OFF"}
            </span>
          </button>
          <div
            className={`simulation-pill simulation-pill--${connectionMode}`}
            title={apiError ?? "All vessel and statistics data are simulated."}
            aria-label={
              connectionMode === "offline"
                ? `Offline demo mode. ${apiError ?? "The API is unavailable."} Local simulated data is active.`
                : connectionMode === "connecting"
                  ? "Connecting to the PortSafe simulation API."
                  : connectionMode === "streaming"
                    ? "Connected to the live simulation stream. All data are simulated."
                    : `API connected; using REST updates. ${apiError ?? ""} All data are simulated.`
            }
            role="status"
            aria-live="polite"
          >
            <span className="simulation-dot" />
            <span>
              {connectionMode === "offline"
                ? "OFFLINE DEMO"
                : connectionMode === "connecting"
                  ? "CONNECTING"
                  : connectionMode === "streaming"
                    ? "LIVE SIM"
                    : "API FALLBACK"}
            </span>
          </div>
          {loading && <span className="topbar-loading" aria-label="Loading simulated data" />}
          <button className="icon-button notification-button" type="button" aria-label="Notifications">
            <Bell size={18} strokeWidth={1.8} />
            <span className="notification-indicator" />
          </button>
          <button className="profile-button" type="button" aria-label="Profile menu">
            <span className="profile-avatar"><UserRound size={16} /></span>
            <ChevronDown size={14} className="profile-chevron" />
          </button>
        </div>
      </div>
    </header>
  );
}
