import { useEffect, useRef, useState } from "react";
import {
  Map as MapLibreMap,
  Marker,
  NavigationControl,
  ScaleControl,
  setWorkerUrl,
} from "maplibre-gl";
import mapWorkerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import { Crosshair, LocateFixed } from "lucide-react";
import { vesselColors } from "../../data/vessels";
import { mapStyleUrl } from "../../services/mapStyle";
import type { Port, Vessel } from "../../types/vessel";
import { createVesselMarker } from "./VesselMarker";

type Props = {
  port: Port;
  vessels: Vessel[];
  focusedVesselId: string | null;
  loading: boolean;
  onFocusedVesselChange: (id: string | null) => void;
};

setWorkerUrl(mapWorkerUrl);

type MountedMarker = {
  id: string;
  marker: Marker;
  setSelected: (selected: boolean) => void;
};

export function VesselMap({
  port,
  vessels,
  focusedVesselId,
  loading,
  onFocusedVesselChange,
}: Props) {
  const containerRef = useRef<HTMLDivElement>(null);
  const mapRef = useRef<MapLibreMap | null>(null);
  const markersRef = useRef<MountedMarker[]>([]);
  const focusedVesselIdRef = useRef(focusedVesselId);
  focusedVesselIdRef.current = focusedVesselId;
  const [mapLoaded, setMapLoaded] = useState(false);
  const lastPortIdRef = useRef(port.id);

  useEffect(() => {
    if (!containerRef.current) return;

    const map = new MapLibreMap({
      container: containerRef.current,
      style: mapStyleUrl,
      center: port.position,
      zoom: port.zoom,
      cooperativeGestures: true,
    });

    const updateMarkerScale = () => {
      const scale = Math.min(1.12, Math.max(0.78, 0.78 + (map.getZoom() - 6) * 0.055));
      markersRef.current.forEach(({ marker }) => {
        marker.getElement()
          .querySelector<HTMLElement>(".vessel-direction")
          ?.style.setProperty("--zoom-scale", String(scale));
      });
    };

    map.addControl(
      new NavigationControl({ showCompass: true, showZoom: true }),
      "bottom-right",
    );
    map.addControl(new ScaleControl({ maxWidth: 110, unit: "metric" }), "top-right");
    map.on("load", () => {
      setMapLoaded(true);
      updateMarkerScale();
    });
    map.on("zoom", updateMarkerScale);
    map.on("click", () => onFocusedVesselChange(null));
    mapRef.current = map;

    const resizeObserver = new ResizeObserver(() => map.resize());
    resizeObserver.observe(containerRef.current);

    return () => {
      resizeObserver.disconnect();
      markersRef.current.forEach(({ marker }) => marker.remove());
      markersRef.current = [];
      map.remove();
      mapRef.current = null;
    };
  }, []);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;

    markersRef.current.forEach(({ marker }) => marker.remove());
    markersRef.current = vessels.map((vessel) => {
      const vesselMarker = createVesselMarker(
        vessel,
        () => onFocusedVesselChange(
          focusedVesselIdRef.current === vessel.id ? null : vessel.id,
        ),
      );
      const marker = new Marker({ element: vesselMarker.element, anchor: "center" })
        .setLngLat(vessel.position)
        .addTo(map);
      return {
        id: vessel.id,
        marker,
        setSelected: vesselMarker.setSelected,
      };
    });
    const zoomScale = Math.min(1.12, Math.max(0.78, 0.78 + (map.getZoom() - 6) * 0.055));
    markersRef.current.forEach(({ marker }) => {
      marker.getElement()
        .querySelector<HTMLElement>(".vessel-direction")
        ?.style.setProperty("--zoom-scale", String(zoomScale));
    });

    return () => {
      markersRef.current.forEach(({ marker }) => marker.remove());
      markersRef.current = [];
    };
  }, [mapLoaded, vessels]);

  useEffect(() => {
    markersRef.current.forEach(({ id, setSelected }) => {
      setSelected(focusedVesselId === id);
    });
  }, [focusedVesselId, onFocusedVesselChange, vessels]);

  useEffect(() => {
    const map = mapRef.current;
    if (!map || !mapLoaded) return;
    if (lastPortIdRef.current !== port.id) {
      lastPortIdRef.current = port.id;
      map.flyTo({ center: port.position, zoom: port.zoom, duration: 1000 });
    }
  }, [mapLoaded, port]);

  useEffect(() => {
    if (!focusedVesselId || !mapRef.current) return;
    const vessel = vessels.find((item) => item.id === focusedVesselId);
    if (vessel) {
      mapRef.current.flyTo({
        center: vessel.position,
        zoom: Math.max(mapRef.current.getZoom(), 12),
        duration: 900,
        essential: true,
      });
    }
  }, [focusedVesselId, vessels]);

  const resetView = () => {
    mapRef.current?.flyTo({
      center: port.position,
      zoom: port.zoom,
      bearing: 0,
      pitch: 0,
      duration: 900,
    });
    onFocusedVesselChange(null);
  };

  return (
    <section className="map-frame" aria-label={`${port.name} simulated vessel map`}>
      <div className="map-canvas" ref={containerRef} />
      <div className="map-location-tag">
        <span className="location-symbol"><Crosshair size={14} /></span>
        <span>
          <strong>{port.name}</strong>
          <small>{port.region}</small>
        </span>
      </div>
      <div className="map-data-label">
        <span className="map-data-indicator" />
        {loading ? "CONNECTING TO API" : "SIMULATED POSITIONS"}
      </div>
      <button className="map-reset-button" type="button" onClick={resetView}>
        <LocateFixed size={15} />
        <span>Reset view</span>
      </button>
      <div className="map-legend" aria-label="Vessel type legend">
        {Object.entries(vesselColors).map(([type, color]) => (
          <span className="legend-item" key={type}>
            <i style={{ backgroundColor: color }} />
            {type}
          </span>
        ))}
      </div>
      {!loading && vessels.length === 0 && (
        <div className="map-empty-state" role="status">
          <strong>No simulated vessels in this port</strong>
          <span>Choose another port or check back later.</span>
        </div>
      )}
      <div className="map-sim-stamp">DEMO ENVIRONMENT <span>·</span> NOT LIVE AIS</div>
    </section>
  );
}
