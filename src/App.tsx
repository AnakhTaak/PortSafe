import { lazy, Suspense, useCallback, useState } from "react";
import { AppSidebar } from "./components/layout/AppSidebar";
import { TopBar } from "./components/layout/TopBar";
import { StatsStrip } from "./components/dashboard/StatsStrip";
import { useDashboard } from "./hooks/useDashboard";
import type { ObservationFrame } from "./types/vessel";
import type { DataMode } from "./types/environmental";
import "./styles/app.css";

const SimulationControls = lazy(() =>
  import("./components/map/SimulationControls").then((module) => ({
    default: module.SimulationControls,
  })));
const VesselMap = lazy(() =>
  import("./components/map/VesselMap").then((module) => ({
    default: module.VesselMap,
  })));
const PlaceholderPage = lazy(() =>
  import("./pages/PlaceholderPage").then((module) => ({
    default: module.PlaceholderPage,
  })));
const AnalyticsPage = lazy(() => import("./pages/AnalyticsPage"));
const PortOperationsPage = lazy(() => import("./pages/PortOperationsPage"));
const ReportsPage = lazy(() => import("./pages/ReportsPage"));
const WeatherPage = lazy(() => import("./pages/WeatherPage"));

function PageLoading() {
  return (
    <div className="page-loading" role="status">
      <span className="analytics-spinner" />
      <span>Opening PortSafe workspace...</span>
    </div>
  );
}

export default function App() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
  const [playbackFrame, setPlaybackFrame] = useState<ObservationFrame | null>(null);
  const [dataMode, setDataMode] = useState<DataMode>("simulation");
  const dashboard = useDashboard();

  const focusVessel = useCallback((id: string) => {
    const vessel = dashboard.allVessels.find((item) => item.id === id);
    if (vessel) dashboard.setSelectedPortId(vessel.portId);
    dashboard.setFocusedVesselId(id);
    dashboard.setActivePage("Overview");
  }, [
    dashboard.setActivePage,
    dashboard.setFocusedVesselId,
    dashboard.setSelectedPortId,
    dashboard.allVessels,
  ]);

  return (
    <main className="app-shell">
      <AppSidebar
        activePage={dashboard.activePage}
        collapsed={sidebarCollapsed}
        connectionMode={dashboard.connectionMode}
        onCollapse={() => setSidebarCollapsed((collapsed) => !collapsed)}
        onNavigate={dashboard.setActivePage}
      />
      <section className="workspace">
        <TopBar
          selectedPort={dashboard.selectedPort}
          ports={dashboard.ports}
          vessels={dashboard.allVessels}
          focusedVessel={dashboard.selectedVessel}
          connectionMode={dashboard.connectionMode}
          dataMode={dataMode}
          apiError={dashboard.streamError ?? dashboard.apiError}
          loading={dashboard.loading}
          onPortChange={(portId) => {
            dashboard.setSelectedPortId(portId);
            dashboard.setFocusedVesselId(null);
          }}
          onDataModeChange={setDataMode}
          onFocusVessel={focusVessel}
        />
        <Suspense fallback={<PageLoading />}>
          {dashboard.activePage === "Overview" ? (
            <>
              <StatsStrip statistics={dashboard.statistics} loading={dashboard.loading} />
              {dataMode === "official" && (
                <div className="official-map-note" role="status">
                  Official environmental mode · Vessel positions and traffic statistics remain simulated.
                </div>
              )}
              <div className="map-workspace">
                <VesselMap
                  port={dashboard.selectedPort}
                  vessels={playbackFrame
                    ? playbackFrame.vessels.filter(
                      (vessel) => vessel.portId === dashboard.selectedPort.id,
                    )
                    : dashboard.visibleVessels}
                  focusedVesselId={dashboard.focusedVesselId}
                  onFocusedVesselChange={dashboard.setFocusedVesselId}
                  loading={dashboard.loading}
                  connectionMode={dashboard.connectionMode}
                  lastUpdated={playbackFrame?.recordedAt ?? dashboard.lastUpdated}
                  playback={playbackFrame !== null}
                >
                  <SimulationControls
                    key={dashboard.selectedPort.id}
                    portId={dashboard.selectedPort.id}
                    status={dashboard.simulationStatus}
                    busy={dashboard.simulationBusy}
                    error={dashboard.simulationActionError ?? dashboard.streamError}
                    lastUpdated={dashboard.lastUpdated}
                    onSimulationAction={dashboard.performSimulationAction}
                    onPlaybackChange={setPlaybackFrame}
                  />
                </VesselMap>
              </div>
            </>
          ) : dashboard.activePage === "Analytics" ? (
            <AnalyticsPage
              ports={dashboard.ports}
              selectedPortId={dashboard.selectedPort.id}
              dataMode={dataMode}
              onPortChange={dashboard.setSelectedPortId}
            />
          ) : dashboard.activePage === "Port Operations" ? (
            <PortOperationsPage
              ports={dashboard.ports}
              selectedPortId={dashboard.selectedPort.id}
              dataMode={dataMode}
              onPortChange={dashboard.setSelectedPortId}
            />
          ) : dashboard.activePage === "Reports" ? (
            <ReportsPage
              ports={dashboard.ports}
              selectedPortId={dashboard.selectedPort.id}
              dataMode={dataMode}
              onPortChange={dashboard.setSelectedPortId}
            />
          ) : dashboard.activePage === "Weather" ? (
            <WeatherPage
              port={dashboard.selectedPort}
              dataMode={dataMode}
              onDataModeChange={setDataMode}
            />
          ) : (
            <PlaceholderPage page={dashboard.activePage} />
          )}
        </Suspense>
      </section>
    </main>
  );
}
