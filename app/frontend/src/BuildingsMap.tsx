import { Map as MapLibreMap, ScaleControl, setWorkerUrl, type ExpressionSpecification, type FilterSpecification, type LngLat } from "maplibre-gl";
import workerUrl from "maplibre-gl/dist/maplibre-gl-worker.mjs?url";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { BASEMAP_STYLE } from "./basemap";
import { fillColor, matchOutlined, MATCH_OUTLINE, pointStrokeWidth, strokeColor, visible, type Styling } from "./mapStyle";
import type { View } from "./SidePanel";
import type { Month } from "./timeline";

// Vite serves dependencies from its own cache, where MapLibre cannot find its worker file by itself.
setWorkerUrl(workerUrl);

// buildings are only requested from this zoom; tiles of smaller zooms are too large
const BUILDINGS_MIN_ZOOM = 13;
const BRNO: [number, number] = [16.608, 49.195];

/** A version is shown in month m when start_month <= m and (it has no end_month or m < end_month). */
function validIn(m: Month): ExpressionSpecification {
  return [
    "all",
    ["<=", ["get", "start_month"], m],
    ["any", ["!", ["has", "end_month"]], ["<", m, ["get", "end_month"]]],
  ];
}

function layerFilter(geometry: "Polygon" | "Point", m: Month, styling: Styling): FilterSpecification {
  return ["all", ["==", ["geometry-type"], geometry], validIn(m), visible(styling)];
}

function outlineFilter(m: Month, styling: Styling): FilterSpecification {
  return ["all", ["==", ["geometry-type"], "Polygon"], validIn(m), matchOutlined(styling)];
}

/** Outline of the selected building in the version valid in month m; nothing without a selection. */
function selectionFilter(geometry: "Polygon" | "Point", m: Month, code: number | null): FilterSpecification {
  return ["all", ["==", ["geometry-type"], geometry], ["==", ["get", "code"], code ?? -1], validIn(m)];
}

const SELECTION_COLOR = "#d6006e"; // not used by any colouring
const BUILDING_LAYERS = ["buildings-fill", "buildings-point"];

/** Where the map should move: the extent of an area, or a building. A new object moves it again. */
export type Focus = { bbox: [number, number, number, number] } | { center: [number, number] };

// close enough to tell a building from its neighbours
const BUILDING_ZOOM = 17;

interface Props {
  month: Month;
  styling: Styling;
  selectedCode: number | null;
  focus: Focus | null;
  onView: (view: View) => void;
  onSelect: (code: number) => void;
  /** Laid over the map, such as its legend. */
  children?: ReactNode;
}

export default function BuildingsMap({ month, styling, selectedCode, focus, onView, onSelect, children }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<MapLibreMap | null>(null);
  const monthRef = useRef(month);
  const stylingRef = useRef(styling);
  const selectedRef = useRef(selectedCode);
  const [zoomedOut, setZoomedOut] = useState(false);

  monthRef.current = month;
  stylingRef.current = styling;
  selectedRef.current = selectedCode;

  useEffect(() => {
    const instance = new MapLibreMap({
      container: container.current!,
      style: BASEMAP_STYLE,
      center: BRNO,
      zoom: 14,
      // all credits are in the footer of the page
      attributionControl: false,
      // counts in the map view are for a rectangle with north up
      dragRotate: false,
      pitchWithRotate: false,
      touchPitch: false,
    });
    instance.addControl(new ScaleControl({ unit: "metric" }), "bottom-left");
    instance.touchZoomRotate.disableRotation();
    instance.keyboard.disableRotation();
    map.current = instance;

    // not "load", which also waits for the tiles of the base map
    instance.on("style.load", () => {
      const firstLabel = instance.getStyle().layers.find((layer) => layer.type === "symbol")?.id;
      instance.addSource("buildings", {
        type: "vector",
        tiles: [`${window.location.origin}/api/tiles/{z}/{x}/{y}.mvt`],
        minzoom: BUILDINGS_MIN_ZOOM,
        maxzoom: 16,
      });
      instance.addLayer({
        id: "buildings-fill",
        type: "fill",
        source: "buildings",
        "source-layer": "buildings",
        minzoom: BUILDINGS_MIN_ZOOM,
        filter: layerFilter("Polygon", monthRef.current, stylingRef.current),
        paint: { "fill-color": fillColor(stylingRef.current), "fill-opacity": 0.85, "fill-outline-color": strokeColor(stylingRef.current) },
      }, firstLabel);
      instance.addLayer({
        id: "buildings-match-outline",
        type: "line",
        source: "buildings",
        "source-layer": "buildings",
        minzoom: BUILDINGS_MIN_ZOOM,
        filter: outlineFilter(monthRef.current, stylingRef.current),
        paint: { "line-color": MATCH_OUTLINE, "line-width": 1.2 },
      }, firstLabel);
      instance.addLayer({
        id: "buildings-point",
        type: "circle",
        source: "buildings",
        "source-layer": "buildings",
        minzoom: BUILDINGS_MIN_ZOOM,
        filter: layerFilter("Point", monthRef.current, stylingRef.current),
        paint: {
          "circle-color": fillColor(stylingRef.current),
          "circle-radius": 3,
          "circle-stroke-color": strokeColor(stylingRef.current),
          "circle-stroke-width": pointStrokeWidth(stylingRef.current),
        },
      }, firstLabel);
      instance.addLayer({
        id: "selected-outline",
        type: "line",
        source: "buildings",
        "source-layer": "buildings",
        minzoom: BUILDINGS_MIN_ZOOM,
        filter: selectionFilter("Polygon", monthRef.current, selectedRef.current),
        paint: { "line-color": SELECTION_COLOR, "line-width": 3 },
      }, firstLabel);
      instance.addLayer({
        id: "selected-point",
        type: "circle",
        source: "buildings",
        "source-layer": "buildings",
        minzoom: BUILDINGS_MIN_ZOOM,
        filter: selectionFilter("Point", monthRef.current, selectedRef.current),
        paint: { "circle-color": "#fff", "circle-radius": 5, "circle-stroke-color": SELECTION_COLOR, "circle-stroke-width": 3 },
      }, firstLabel);
    });

    const reportView = () => {
      const bounds = instance.getBounds();
      onView({ west: bounds.getWest(), south: bounds.getSouth(), east: bounds.getEast(), north: bounds.getNorth() });
    };
    reportView();
    instance.on("moveend", reportView);

    let clicked: LngLat | null = null;
    instance.on("click", BUILDING_LAYERS, (event) => {
      const code = event.features?.[0]?.properties.code;
      if (code === undefined) return;
      clicked = event.lngLat;
      onSelect(Number(code));
    });
    // opening the detail panel makes the map narrower, which can push the clicked building out of view
    instance.on("resize", () => {
      if (clicked && !instance.getBounds().contains(clicked)) instance.easeTo({ center: clicked });
      clicked = null;
    });
    instance.on("mouseenter", BUILDING_LAYERS, () => (instance.getCanvas().style.cursor = "pointer"));
    instance.on("mouseleave", BUILDING_LAYERS, () => (instance.getCanvas().style.cursor = ""));
    instance.on("zoom", () => setZoomedOut(instance.getZoom() < BUILDINGS_MIN_ZOOM));
    return () => instance.remove();
  }, []);

  // Changing the month, colouring or filters only changes the style: the tiles stay as they are.
  useEffect(() => {
    const instance = map.current;
    if (!instance?.getLayer("buildings-fill")) return;
    instance.setFilter("buildings-fill", layerFilter("Polygon", month, styling));
    instance.setFilter("buildings-point", layerFilter("Point", month, styling));
    instance.setFilter("buildings-match-outline", outlineFilter(month, styling));
    instance.setPaintProperty("buildings-fill", "fill-color", fillColor(styling));
    instance.setPaintProperty("buildings-fill", "fill-outline-color", strokeColor(styling));
    instance.setPaintProperty("buildings-point", "circle-color", fillColor(styling));
    instance.setPaintProperty("buildings-point", "circle-stroke-color", strokeColor(styling));
    instance.setPaintProperty("buildings-point", "circle-stroke-width", pointStrokeWidth(styling));
  }, [month, styling]);

  useEffect(() => {
    const instance = map.current;
    if (!instance?.getLayer("selected-outline")) return;
    instance.setFilter("selected-outline", selectionFilter("Polygon", month, selectedCode));
    instance.setFilter("selected-point", selectionFilter("Point", month, selectedCode));
  }, [month, selectedCode]);

  useEffect(() => {
    const instance = map.current;
    if (!instance || !focus) return;
    if ("bbox" in focus) {
      // a large area would be shown whole only below the zoom where buildings appear
      const camera = instance.cameraForBounds(focus.bbox, { padding: 40, maxZoom: BUILDING_ZOOM });
      if (camera) instance.flyTo({ ...camera, zoom: Math.max(camera.zoom ?? 0, BUILDINGS_MIN_ZOOM) });
    } else instance.flyTo({ center: focus.center, zoom: Math.max(instance.getZoom(), BUILDING_ZOOM) });
  }, [focus]);

  return (
    <div className="map" ref={container}>
      {zoomedOut && <div className="hint">Přibližte mapu, aby se zobrazily budovy.</div>}
      {children}
    </div>
  );
}
