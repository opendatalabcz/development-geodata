import type { FilterSpecification, LayerSpecification, SourceSpecification, StyleSpecification } from "maplibre-gl";

export const BASEMAP_STYLE = "https://tiles.openfreemap.org/styles/positron";

// The credits OpenFreeMap sends with its tiles, separated like the other credits on the map.
const ATTRIBUTION = [
  '<a href="https://openfreemap.org" target="_blank" rel="noopener">OpenFreeMap</a>',
  '<a href="https://www.openmaptiles.org/" target="_blank" rel="noopener">© OpenMapTiles</a>',
  'Data from <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">OpenStreetMap</a>',
].join(" | ");

const LAND = "#f3f5f7";
const WATER = "#d9e3eb";
const STREET = "#ffffff";
const STREET_EDGE = "#dfe4e9";
const LABEL = "#323f4b";

// Only streets, water and names are kept. In particular not the buildings of OpenStreetMap: they
// show the present state, whatever month is chosen.
const COLORS: Record<string, string> = {
  background: LAND,
  water: WATER,
  waterway: WATER,
  tunnel_motorway_casing: STREET_EDGE,
  tunnel_motorway_inner: STREET,
  highway_minor: STREET,
  highway_major_casing: STREET_EDGE,
  highway_major_inner: STREET,
  highway_major_subtle: STREET_EDGE,
  highway_motorway_casing: STREET_EDGE,
  highway_motorway_inner: STREET,
  highway_motorway_subtle: STREET_EDGE,
  highway_motorway_bridge_casing: STREET_EDGE,
  highway_motorway_bridge_inner: STREET,
  waterway_line_label: LABEL,
  "highway-name-minor": LABEL,
  "highway-name-major": LABEL,
  label_other: LABEL,
  label_village: LABEL,
  label_town: LABEL,
  label_city: LABEL,
  label_city_capital: LABEL,
};

function quietLayer(layer: LayerSpecification): LayerSpecification[] {
  const color = COLORS[layer.id];
  if (!color) return [];
  const colors = layer.type === "symbol" ? { "text-color": color, "text-halo-color": "#fff" } : { [`${layer.type}-color`]: color };
  const quiet = { ...layer, paint: { ...layer.paint, ...colors } } as LayerSpecification;
  if (quiet.id === "highway_minor" && quiet.type === "line") {
    // without service roads and tracks
    quiet.filter = ["all", quiet.filter, ["==", ["get", "class"], "minor"]] as FilterSpecification;
  }
  return [quiet];
}

export function quietStyle(style: StyleSpecification): StyleSpecification {
  const openmaptiles = { ...style.sources.openmaptiles, attribution: ATTRIBUTION } as SourceSpecification;
  return { ...style, sources: { openmaptiles }, layers: style.layers.flatMap(quietLayer) };
}
