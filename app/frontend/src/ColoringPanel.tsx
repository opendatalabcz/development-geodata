import type { Coloring, Attribute } from "./coloring";
import { formatMonth, type DatasetRange, type Month } from "./timeline";

/** Map view in degrees. */
export interface View {
  west: number;
  south: number;
  east: number;
  north: number;
}

export interface Counts {
  total: number;
  in_view: number;
  without_location: number;
  classes: { total: number; in_view: number }[] | null;
}

const number = (n: number) => n.toLocaleString("cs");

interface Props {
  month: Month;
  range: DatasetRange;
  attributes: Attribute[] | null;
  counts: Counts | null;
  /** Buildings in each class of `coloring`, null while they load. */
  classCounts: Counts["classes"];
  attribute: string | null;
  coloring: Coloring | null;
  failed: boolean;
  onAttribute: (attribute: string | null) => void;
}

export default function ColoringPanel(props: Props) {
  const { month, range, attributes, counts, classCounts, attribute, coloring, failed, onAttribute } = props;
  const filled = counts && coloring && classCounts ? counts.total - classCounts[classCounts.length - 1].total : null;

  return (
    <aside className="panel coloring" aria-label="Obarvení mapy">
      <p className="summary">
        {counts ? (
          <>
            <strong>{number(counts.total)}</strong> platných budov, {number(counts.in_view)} ve výřezu
          </>
        ) : (
          "Načítání…"
        )}
        <br />
        <span className="muted">k datu {formatMonth(month, range)}</span>
        {counts && counts.without_location > 0 && (
          <>
            <br />
            <span className="muted">{number(counts.without_location)} z nich nemá v registru polohu a na mapě není</span>
          </>
        )}
      </p>
      {failed && <p className="notice">Údaje se nepodařilo načíst.</p>}

      <label>
        Obarvit podle
        <select value={attribute ?? ""} onChange={(event) => onAttribute(event.target.value || null)}>
          <option value="">— bez obarvení —</option>
          {attributes?.map((a) => (
            <option key={a.name} value={a.name}>
              {a.label}
            </option>
          ))}
        </select>
      </label>
      {counts && filled !== null && counts.total > 0 && (
        <p className="muted">
          Vyplněno u {number(filled)} z {number(counts.total)} budov ({Math.round((100 * filled) / counts.total)} %)
        </p>
      )}

      <p className="muted">Bod na mapě je budova bez obrysu. Klik na budovu otevře její detail.</p>
    </aside>
  );
}
