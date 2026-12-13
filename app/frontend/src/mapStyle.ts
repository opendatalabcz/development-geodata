import type { ExpressionSpecification } from "maplibre-gl";
import { colorExpression, notHidden, outlineColor, type Coloring } from "./coloring";
import type { Month } from "./timeline";
import { isActive, MATCH, stateExpression, UNDETERMINED, type Filter, type FilterState } from "./filters";

/** What decides how buildings look: the colouring, the filters and the legend rows switched off. */
export interface Styling {
  coloring: Coloring | null;
  filters: Filter[];
  numeric: (attribute: string) => boolean;
  hiddenStates: FilterState[];
  /** Removed buildings stay on the map in their last known shape. */
  showRemoved: boolean;
  /** Buildings without a completion year are shown grey before they appeared in the registry. */
  showUnknownStart: boolean;
}

export const REMOVED_COLORS = { fill: "#f6b3ab", outline: "#d4675a" };
// buildings without a completion year, before they appeared in the registry
export const UNKNOWN_START_COLORS = { fill: "#c4c9cf", outline: "#8c949c" };

/** A version is shown in month m when start_month <= m and (it has no end_month or m < end_month). */
export function validIn(m: Month): ExpressionSpecification {
  return [
    "all",
    ["<=", ["get", "start_month"], m],
    ["any", ["!", ["has", "end_month"]], ["<", m, ["get", "end_month"]]],
  ];
}

/** First versions without a completion date in a month before they appeared in the registry: nobody
 * knows whether the building stood then. */
export function beforeUnknownStart(m: Month): ExpressionSpecification {
  return ["all", ["==", ["get", "start_unknown"], true], ["<", m, ["get", "start_month"]]];
}

/** The last version of a building removed by month m. */
export function removedBy(m: Month): ExpressionSpecification {
  return ["all", ["==", ["get", "removed"], true], ["<=", ["get", "end_month"], m]];
}

export const FILTER_COLORS = [
  { fill: "#2563eb", outline: "#1e3a8a" }, // matches
  { fill: "#fcd34d", outline: "#92600a" }, // cannot be determined
  { fill: "#dde1e6", outline: "#c3cad2" }, // does not match
];
// with a colouring the fill is the class, so a match is marked by a dark outline
export const MATCH_OUTLINE = "#111827";

const filtered = (styling: Styling) => styling.filters.some(isActive);
/** Coloured and filtered at once. */
export const combined = (styling: Styling) => styling.coloring !== null && filtered(styling);

function byState(styling: Styling, match: unknown, undetermined: unknown, noMatch: unknown): ExpressionSpecification {
  return ["match", stateExpression(styling.filters, styling.numeric), MATCH, match, UNDETERMINED, undetermined, noMatch] as ExpressionSpecification;
}

export function visible(styling: Styling): ExpressionSpecification {
  if (!filtered(styling)) return notHidden(styling.coloring);
  const shown = (state: FilterState) => !styling.hiddenStates.includes(state);
  return byState(styling, shown(MATCH) ? notHidden(styling.coloring) : false, shown(UNDETERMINED), shown(2));
}

export function fillColor(styling: Styling): string | ExpressionSpecification {
  if (!filtered(styling)) return colorExpression(styling.coloring);
  const match = styling.coloring ? colorExpression(styling.coloring, true) : FILTER_COLORS[MATCH].fill;
  return byState(styling, match, FILTER_COLORS[1].fill, FILTER_COLORS[2].fill);
}

export function strokeColor(styling: Styling): string | ExpressionSpecification {
  if (!filtered(styling)) return outlineColor(styling.coloring);
  const match = styling.coloring ? MATCH_OUTLINE : FILTER_COLORS[MATCH].outline;
  return byState(styling, match, FILTER_COLORS[1].outline, FILTER_COLORS[2].outline);
}

export function pointStrokeWidth(styling: Styling): number | ExpressionSpecification {
  return combined(styling) ? byState(styling, 1.5, 0.5, 0.5) : 0.5;
}

/** Buildings that get the dark outline of a match. */
export function matchOutlined(styling: Styling): ExpressionSpecification {
  if (!combined(styling)) return ["literal", false] as unknown as ExpressionSpecification;
  return ["all", ["==", stateExpression(styling.filters, styling.numeric), MATCH], visible(styling)];
}
