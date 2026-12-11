import type { ExpressionSpecification } from "maplibre-gl";

/** Keeps buildings whose value is one of `codes` or lies between `min` and `max` (for a numeric
 * attribute); with `missing` also those whose value is not filled in. */
export interface Filter {
  attribute: string;
  codes: number[];
  min: number | null;
  max: number | null;
  missing: boolean;
}

/** Filter states, as the backend counts them. */
export const MATCH = 0;
export const UNDETERMINED = 1;
export const NO_MATCH = 2;
export type FilterState = typeof MATCH | typeof UNDETERMINED | typeof NO_MATCH;

export const STATE_LABELS = ["odpovídá filtrům", "nelze určit", "neodpovídá filtrům"];

export function emptyFilter(attribute: string): Filter {
  return { attribute, codes: [], min: null, max: null, missing: false };
}

/** A filter with nothing chosen yet does not filter. */
export function isActive(filter: Filter): boolean {
  return filter.codes.length > 0 || filter.min !== null || filter.max !== null || filter.missing;
}

/** The filters as the counts endpoint takes them; null without active filters. */
export function encodeFilters(filters: Filter[], numeric: (attribute: string) => boolean): string | null {
  const active = filters.filter(isActive);
  if (active.length === 0) return null;
  return JSON.stringify(
    active.map((f) =>
      numeric(f.attribute)
        ? { attribute: f.attribute, min: f.min, max: f.max, missing: f.missing }
        : { attribute: f.attribute, codes: f.codes, missing: f.missing },
    ),
  );
}

/** The filter state of a building in a map tile; the same rules as the backend's. */
export function stateExpression(filters: Filter[], numeric: (attribute: string) => boolean): ExpressionSpecification {
  const active = filters.filter(isActive);
  if (active.length === 0) return ["literal", MATCH] as unknown as ExpressionSpecification;
  const holds: ExpressionSpecification[] = [];
  const contradicted: ExpressionSpecification[] = [];
  for (const f of active) {
    const value: ExpressionSpecification = ["get", f.attribute];
    let knownHolds: ExpressionSpecification;
    if (numeric(f.attribute)) {
      const bounds: ExpressionSpecification[] = [];
      if (f.min !== null) bounds.push([">=", value, f.min]);
      if (f.max !== null) bounds.push(["<=", value, f.max]);
      knownHolds = bounds.length > 0 ? ["all", ...bounds] : (["literal", false] as unknown as ExpressionSpecification);
    } else {
      knownHolds = ["in", value, ["literal", f.codes]];
    }
    const known: ExpressionSpecification = ["has", f.attribute];
    holds.push(["case", known, knownHolds, f.missing]);
    contradicted.push(["all", known, ["!", knownHolds]]);
  }
  return ["case", ["all", ...holds], MATCH, ["any", ...contradicted], NO_MATCH, UNDETERMINED];
}
