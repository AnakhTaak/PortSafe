import { CloudSun, DatabaseZap } from "lucide-react";
import { OfficialEnvironmentPanel } from "../components/official/OfficialEnvironmentPanel";
import { useOfficialEnvironment } from "../hooks/useOfficialEnvironment";
import type { DataMode } from "../types/environmental";
import type { Port } from "../types/vessel";

type Props = {
  port: Port;
  dataMode: DataMode;
  onDataModeChange: (mode: DataMode) => void;
};

export function WeatherPage({ port, dataMode, onDataModeChange }: Props) {
  const environment = useOfficialEnvironment(
    port.id,
    dataMode === "official",
  );

  return (
    <main className="content-page weather-page" aria-labelledby="weather-title">
      <header className="content-page-heading">
        <div>
          <span className="page-eyebrow">MARINE CONDITIONS</span>
          <h1 id="weather-title">Weather &amp; tides</h1>
          <p>Government weather observations, marine forecasts, and nearby water-level stations.</p>
        </div>
        {dataMode === "official" ? (
          <span className="official-mode-badge"><span /> OFFICIAL PUBLIC DATA</span>
        ) : (
          <span className="page-data-badge"><span /> SIMULATION MODE</span>
        )}
      </header>

      {dataMode === "official" ? (
        <OfficialEnvironmentPanel state={environment} />
      ) : (
        <section className="weather-mode-prompt">
          <span className="weather-mode-icon"><CloudSun size={21} /></span>
          <span className="page-eyebrow">LIVE SOURCE REQUESTS ARE OFF</span>
          <h2>Official conditions are available separately from vessel simulation.</h2>
          <p>
            Choose Official Data in the top bar to request attributed Canadian
            weather and tide observations. Vessel positions remain simulated
            in either mode.
          </p>
          <button
            type="button"
            className="weather-enable-button"
            onClick={() => onDataModeChange("official")}
          >
            <DatabaseZap size={15} /> Load official weather &amp; tide data
          </button>
        </section>
      )}
    </main>
  );
}

export default WeatherPage;
