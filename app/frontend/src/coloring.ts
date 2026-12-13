import type { ExpressionSpecification } from "maplibre-gl";

export interface Attribute {
  name: string;
  label: string;
  numeric: boolean;
}

export interface ColorClass {
  role: "interval" | "value" | "other" | "undetermined" | "missing";
  label: string;
  codes?: number[];
}

/** Classes of one attribute; `breaks` are the lower bounds of the second and later intervals. */
export interface Classes {
  breaks: number[] | null;
  classes: ColorClass[];
}

/** Chosen colouring with its classes; hidden classes are kept by label. */
export interface Coloring extends Classes {
  attribute: string;
  hidden: string[];
  key: string;
}

/** The attribute a request is about: two URLs with the same key have the same classes. */
export function classesKey(url: string): string {
  return new URLSearchParams(url.split("?")[1]).get("attribute") ?? "";
}

const PLAIN_COLORS = { fill: "#9488b8", outline: "#665a8c" };
// light to dark in even steps; the lightest is still bluer than the greys of missing values and other buildings
const SEQUENTIAL = ["#bcd7f7", "#8ebbf0", "#5f9de6", "#3a7fd6", "#2464bd", "#184b98", "#0e3170"];
// Every pair, the greys included, can be told apart with red-green colour blindness.
const DISTINCT = ["#4a7be0", "#ecd535", "#63c04f", "#ea4a2a", "#1f2f7a", "#801a1a"];
const NEUTRAL = { other: "#5f666e", undetermined: "#9aa1a9", missing: "#d3d7dc" };

/** With filters, a matching building without a value is white, so it is not taken for a grey
 * building that does not match. */
export function classColors(classes: ColorClass[], withFilters = false): string[] {
  const intervals = classes.filter((c) => c.role === "interval").length;
  return classes.map((c, i) => {
    if (c.role === "value") return DISTINCT[i];
    // fewer intervals than colours are spread over the whole scale
    if (c.role === "interval") {
      return SEQUENTIAL[intervals > 1 ? Math.round((i * (SEQUENTIAL.length - 1)) / (intervals - 1)) : 2];
    }
    return withFilters && c.role === "missing" ? "#ffffff" : NEUTRAL[c.role];
  });
}

/** Position of the class a building belongs to. */
function classIndex({ attribute, breaks, classes }: Coloring): ExpressionSpecification {
  const value: ExpressionSpecification = ["get", attribute];
  const missing = classes.length - 1;
  const known = breaks
    ? breaks.length > 0
      ? ["step", value, 0, ...breaks.flatMap((bound, i) => [bound, i + 1])]
      : 0
    : classes.length > 1
      ? ["match", value, ...classes.slice(0, missing).flatMap((c, i) => [c.codes, i]), missing]
      : missing;
  return ["case", ["!", ["has", attribute]], missing, known] as ExpressionSpecification;
}

export function colorExpression(coloring: Coloring | null, withFilters = false): string | ExpressionSpecification {
  if (!coloring) return PLAIN_COLORS.fill;
  const colors = classColors(coloring.classes, withFilters);
  return [
    "match",
    classIndex(coloring),
    ...colors.flatMap((color, i) => [i, color]),
    NEUTRAL.missing,
  ] as unknown as ExpressionSpecification;
}

export function outlineColor(coloring: Coloring | null): string {
  return coloring ? "rgba(31, 41, 51, 0.5)" : PLAIN_COLORS.outline;
}

/** True for buildings whose class is not hidden in the legend. */
export function notHidden(coloring: Coloring | null): ExpressionSpecification {
  const hidden = coloring ? coloring.classes.flatMap((c, i) => (coloring.hidden.includes(c.label) ? [i] : [])) : [];
  if (!coloring || hidden.length === 0) return ["literal", true] as unknown as ExpressionSpecification;
  return ["!", ["in", classIndex(coloring), ["literal", hidden]]];
}
