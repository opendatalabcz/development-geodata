import { Map as MapLibreMap, ScaleControl, type ExpressionSpecification, type FilterSpecification } from "maplibre-gl";
import "maplibre-gl/dist/maplibre-gl.css";
import { useEffect, useRef, useState, type ReactNode } from "react";
import { BASEMAP_STYLE } from "./basemap";
import type { Focus } from "./BuildingsMap";
import { validIn } from "./mapStyle";
import type { Month } from "./timeline";

/** How a building changed in the period; "unchanged" buildings are only shown for orientation. */
export type ChangeClass = "new" | "removed" | "changed" | "unchanged";

export const CLASS_COLORS: Record<ChangeClass, { fill: string; outline: string }> = {
  new: { fill: "#257de0", outline: "#1a4f8c" },
  removed: { fill: "#f47230", outline: "#a8481a" },
  changed: { fill: "#00b894", outline: "#00745d" },
  unchanged: { fill: "#dde1e6", outline: "#b8c0c8" },
};

/** Months `start` to `end`, both included. */
interface Period {
  start: Month;
  end: Month;
}

// as on the main map
const BUILDINGS_MIN_ZOOM = 13;
const BUILDING_ZOOM = 17;
const BRNO: [number, number] = [16.608, 49.195];
const SELECTION_COLOR = "#d6006e";
const LAYERS = ["changes-fill", "changes-point"];

/** The last version of a building removed in the period. */
function removedIn(p: Period): ExpressionSpecification {
  return ["all", ["==", ["get", "removed"], true], [">=", ["get", "end_month"], p.start], ["<=", ["get", "end_month"], p.end]];
}

/** Every building is shown once: in its version at the end of the period, or in its last version
 * when it was removed during the period. */
function shownIn(p: Period): ExpressionSpecification {
  return ["any", removedIn(p), validIn(p.end)];
}

/** Removed wins over new, and new over changed: a building new in the period and changed later in it
 * is new. */
function changeClass(p: Period): ExpressionSpecification {
  return [
    "case",
    removedIn(p),
    "removed",
    [">=", ["get", "registered"], p.start],
    "new",
    [">=", ["coalesce", ["get", "last_change"], -1], p.start],
    "changed",
    "unchanged",
  ];
}

function colorBy(p: Period, part: "fill" | "outline"): ExpressionSpecification {
  const [n, r, c, u] = (["new", "removed", "changed", "unchanged"] as const).map((k) => CLASS_COLORS[k][part]);
  return ["match", changeClass(p), "new", n, "removed", r, "changed", c, u];
}

function layerFilter(geometry: "Polygon" | "Point", p: Period, hidden: ChangeClass[]): FilterSpecification {
  return [
    "all",
    ["==", ["geometry-type"], geometry],
    shownIn(p),
    ["!", ["in", changeClass(p), ["literal", hidden]]],
  ];
}

function selectionFilter(geometry: "Polygon" | "Point", p: Period, code: number | null): FilterSpecification {
  return ["all", ["==", ["geometry-type"], geometry], ["==", ["get", "code"], code ?? -1], shownIn(p)];
}

interface Props {
  period: Period;
  hidden: ChangeClass[];
  selectedCode: number | null;
  focus: Focus | null;
  /** A building clicked on the map, with the month in which it is shown. */
  onSelect: (code: number, month: Month) => void;
  children?: ReactNode;
}

/** Map of buildings coloured by how they changed in the period. */
export default function ChangesMap({ period, hidden, selectedCode, focus, onSelect, children }: Props) {
  const container = useRef<HTMLDivElement>(null);
  const map = useRef<MapLibreMap | null>(null);
  const latest = useRef({ period, hidden, selectedCode, onSelect });
  latest.current = { period, hidden, selectedCode, onSelect };
  const [zoomedOut, setZoomedOut] = useState(false);

  useEffect(() => {
    const instance = new MapLibreMap({
      container: container.current!,
      style: BASEMAP_STYLE,
      center: BRNO,
      zoom: 14,
      attributionControl: false,
      dragRotate: false,
      pitchWithRotate: false,
      touchPitch: false,
    });
    instance.addControl(new ScaleControl({ unit: "metric" }), "bottom-left");
    instance.touchZoomRotate.disableRotation();
    instance.keyboard.disableRotation();
    map.current = instance;

    instance.on("style.load", () => {
      const { period: p, hidden: h, selectedCode: code } = latest.current;
      const firstLabel = instance.getStyle().layers.find((layer) => layer.type === "symbol")?.id;
      instance.addSource("buildings", {
        type: "vector",
        tiles: [`${window.location.origin}/api/tiles/{z}/{x}/{y}.mvt`],
        minzoom: BUILDINGS_MIN_ZOOM,
        maxzoom: 16,
      });
      const common = { source: "buildings", "source-layer": "buildings", minzoom: BUILDINGS_MIN_ZOOM } as const;
      instance.addLayer({
        ...common,
        id: "changes-fill",
        type: "fill",
        filter: layerFilter("Polygon", p, h),
        paint: { "fill-color": colorBy(p, "fill"), "fill-opacity": 0.9, "fill-outline-color": colorBy(p, "outline") },
      }, firstLabel);
      instance.addLayer({
        ...common,
        id: "changes-point",
        type: "circle",
        filter: layerFilter("Point", p, h),
        paint: {
          "circle-color": colorBy(p, "fill"),
          "circle-radius": 3,
          "circle-stroke-color": colorBy(p, "outline"),
          "circle-stroke-width": 0.5,
        },
      }, firstLabel);
      instance.addLayer({
        ...common,
        id: "changes-selected-outline",
        type: "line",
        filter: selectionFilter("Polygon", p, code),
        paint: { "line-color": SELECTION_COLOR, "line-width": 3 },
      }, firstLabel);
      instance.addLayer({
        ...common,
        id: "changes-selected-point",
        type: "circle",
        filter: selectionFilter("Point", p, code),
        paint: { "circle-color": "#fff", "circle-radius": 5, "circle-stroke-color": SELECTION_COLOR, "circle-stroke-width": 3 },
      }, firstLabel);
    });

    instance.on("click", LAYERS, (event) => {
      const properties = event.features?.[0]?.properties;
      if (!properties) return;
      const { period: p } = latest.current;
      // a removed building is shown in its last month
      const removed = properties.removed && properties.end_month <= p.end;
      latest.current.onSelect(Number(properties.code), removed ? Number(properties.end_month) - 1 : p.end);
    });
    instance.on("mouseenter", LAYERS, () => (instance.getCanvas().style.cursor = "pointer"));
    instance.on("mouseleave", LAYERS, () => (instance.getCanvas().style.cursor = ""));
    instance.on("zoom", () => setZoomedOut(instance.getZoom() < BUILDINGS_MIN_ZOOM));
    // the side panel changes the width of the map
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(container.current!);
    return () => {
      observer.disconnect();
      instance.remove();
    };
  }, []);

  useEffect(() => {
    const instance = map.current;
    if (!instance?.getLayer("changes-fill")) return;
    instance.setFilter("changes-fill", layerFilter("Polygon", period, hidden));
    instance.setFilter("changes-point", layerFilter("Point", period, hidden));
    instance.setPaintProperty("changes-fill", "fill-color", colorBy(period, "fill"));
    instance.setPaintProperty("changes-fill", "fill-outline-color", colorBy(period, "outline"));
    instance.setPaintProperty("changes-point", "circle-color", colorBy(period, "fill"));
    instance.setPaintProperty("changes-point", "circle-stroke-color", colorBy(period, "outline"));
  }, [period.start, period.end, hidden]);

  useEffect(() => {
    const instance = map.current;
    if (!instance?.getLayer("changes-selected-outline")) return;
    instance.setFilter("changes-selected-outline", selectionFilter("Polygon", period, selectedCode));
    instance.setFilter("changes-selected-point", selectionFilter("Point", period, selectedCode));
  }, [period.start, period.end, selectedCode]);

  useEffect(() => {
    const instance = map.current;
    if (!instance || !focus) return;
    if ("bbox" in focus) {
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
