import { Map as MapLibreMap, setWorkerUrl, type ExpressionSpecification, type FilterSpecification } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState } from "react";
import type { Month } from "./timeline";

// Vite serves dependencies from its own cache, where MapLibre cannot find its worker file by itself.
setWorkerUrl(workerUrl);

const BASEMAP_STYLE = "https://tiles.openfreemap.org/styles/positron";
// buildings are only requested from this zoom; tiles of smaller zooms are too large
const BUILDINGS_MIN_ZOOM = 13;
const BRNO: [number, number] = [16.608, 49.195];
// Required by CC BY 4.0: source with the year the data is current to, the conditions, and a note of changes.
const cuzkAttribution = (year: number) =>
  `<a href="https://cuzk.gov.cz/Predpisy/Podminky-poskytovani-prostor-dat-a-sitovych-sluzeb/Podminky-poskytovani-prostorovych-dat-CUZK.aspx" target="_blank" rel="noopener">ČÚZK, ${year}</a> (upraveno)`;

/** A version is shown in month m when start_month <= m and (it has no end_month or m < end_month). */
function validIn(m: Month): ExpressionSpecification {
  return [
    "all",
    ["<=", ["get", "start_month"], m],
    ["any", ["!", ["has", "end_month"]], ["<", m, ["get", "end_month"]]],
  ];
}

function layerFilter(geometry: "Polygon" | "Point", m: Month): FilterSpecification {
  return ["all", ["==", ["geometry-type"], geometry], validIn(m)];
}

export default function BuildingsMap({ month, dataYear }: { month: Month; dataYear: number }) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<MapLibreMap | null>(null);
  const monthRef = useRef(month);
  const [zoomedOut, setZoomedOut] = useState(false);

  monthRef.current = month;

  useEffect(() => {
    const instance = new MapLibreMap({
      container: container.current!,
      style: BASEMAP_STYLE,
      center: BRNO,
      zoom: 14,
    });
    map.current = instance;

    instance.on("load", () => {
      instance.addSource("buildings", {
        type: "vector",
        tiles: [`${window.location.origin}/api/tiles/{z}/{x}/{y}.mvt`],
        minzoom: BUILDINGS_MIN_ZOOM,
        maxzoom: 16,
        attribution: cuzkAttribution(dataYear),
      });
      instance.addLayer({
        id: "buildings-fill",
        type: "fill",
        source: "buildings",
        "source-layer": "buildings",
        minzoom: BUILDINGS_MIN_ZOOM,
        filter: layerFilter("Polygon", monthRef.current),
        paint: { "fill-color": "#d95f0e", "fill-opacity": 0.75, "fill-outline-color": "#7f3b08" },
      });
      instance.addLayer({
        id: "buildings-point",
        type: "circle",
        source: "buildings",
        "source-layer": "buildings",
        minzoom: BUILDINGS_MIN_ZOOM,
        filter: layerFilter("Point", monthRef.current),
        paint: { "circle-color": "#d95f0e", "circle-radius": 3, "circle-stroke-color": "#7f3b08", "circle-stroke-width": 0.5 },
      });
    });
    instance.on("zoom", () => setZoomedOut(instance.getZoom() < BUILDINGS_MIN_ZOOM));
    return () => instance.remove();
  }, []);

  // Changing the month only changes the filter: the tiles stay as they are.
  useEffect(() => {
    const instance = map.current;
    if (!instance?.getLayer("buildings-fill")) return;
    instance.setFilter("buildings-fill", layerFilter("Polygon", month));
    instance.setFilter("buildings-point", layerFilter("Point", month));
  }, [month]);

  return (
    <div className="map" ref={container}>
      {zoomedOut && <div className="hint">Přibližte mapu, aby se zobrazily budovy.</div>}
    </div>
  );
}
