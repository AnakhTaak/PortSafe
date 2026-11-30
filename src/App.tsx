import { useCallback, useState } from "react";
import { AppSidebar } from "./components/layout/AppSidebar";
import { TopBar } from "./components/layout/TopBar";
import { StatsStrip } from "./components/dashboard/StatsStrip";
import { VesselMap } from "./components/map/VesselMap";
import { PlaceholderPage } from "./pages/PlaceholderPage";
import { useDashboard } from "./hooks/useDashboard";
import "./styles/app.css";

export default function App() {
  const [sidebarCollapsed, setSidebarCollapsed] = useState(false);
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
          apiError={dashboard.apiError}
          loading={dashboard.loading}
          onPortChange={(portId) => {
            dashboard.setSelectedPortId(portId);
            dashboard.setFocusedVesselId(null);
          }}
          onFocusVessel={focusVessel}
        />
        {dashboard.activePage === "Overview" ? (
          <>
            <StatsStrip statistics={dashboard.statistics} loading={dashboard.loading} />
            <div className="map-workspace">
              <VesselMap
                port={dashboard.selectedPort}
                vessels={dashboard.visibleVessels}
                focusedVesselId={dashboard.focusedVesselId}
                onFocusedVesselChange={dashboard.setFocusedVesselId}
                loading={dashboard.loading}
              />
            </div>
          </>
        ) : (
          <PlaceholderPage page={dashboard.activePage} />
        )}
      </section>
    </main>
  );
}
