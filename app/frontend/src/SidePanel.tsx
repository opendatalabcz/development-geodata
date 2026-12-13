import type { Attribute, Coloring } from "./coloring";
import FilterPanel from "./FilterPanel";
import { areaName, type Area } from "./SearchBox";
import { isActive, MATCH, type Filter } from "./filters";
import { REMOVED_COLORS, UNKNOWN_START_COLORS } from "./mapStyle";
import { formatMonth, type DatasetRange, type Month } from "./timeline";

/** Map view in degrees. */
export interface View {
  west: number;
  south: number;
  east: number;
  north: number;
}

type Count = { total: number; in_view: number };

export interface Counts {
  total: number;
  in_view: number;
  without_location: number;
  /** With filters, only the matching buildings are counted in the classes. */
  classes: Count[] | null;
  states: Count[] | null;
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
  filters: Filter[];
  area: Area | null;
  failed: boolean;
  showRemoved: boolean;
  showUnknownStart: boolean;
  onShowUnknownStart: (shown: boolean) => void;
  onShowRemoved: (shown: boolean) => void;
  onAttribute: (attribute: string | null) => void;
  onFilters: (filters: Filter[]) => void;
}

export default function SidePanel(props: Props) {
  const { month, range, attributes, counts, classCounts, attribute, coloring, filters, area, failed } = props;
  const activeFilters = filters.filter(isActive).length;
  // with filters the share of filled in values is of the matching buildings
  const whole = activeFilters > 0 ? counts?.states?.[MATCH].total : counts?.total;
  const filled = whole !== undefined && coloring && classCounts ? whole - classCounts[classCounts.length - 1].total : null;

  return (
    <aside className="panel side" aria-label="Obarvení a filtry">
      <p className="summary">
        {counts ? (
          <>
            <strong>{number(counts.total)}</strong> platných budov
            {area && (area.kind === "municipality" ? ` v obci ${area.name}` : ` v části obce ${areaName(area)}`)},{" "}
            {number(counts.in_view)} ve výřezu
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

      <section aria-labelledby="coloring-heading">
        <h2 id="coloring-heading">Obarvení</h2>
        <label>
          Obarvit podle
          <select value={attribute ?? ""} onChange={(event) => props.onAttribute(event.target.value || null)}>
            <option value="">— bez obarvení —</option>
            {attributes?.map((a) => (
              <option key={a.name} value={a.name}>
                {a.label}
              </option>
            ))}
          </select>
        </label>
        {whole !== undefined && filled !== null && whole > 0 && (
          <p className="muted">
            Vyplněno u {number(filled)} z {number(whole)} {activeFilters > 0 ? "odpovídajících " : ""}budov (
            {Math.round((100 * filled) / whole)} %)
          </p>
        )}
        {activeFilters > 0 && <p className="muted">Barvu mají jen budovy odpovídající filtrům.</p>}
      </section>

      <section aria-labelledby="filters-heading">
        <h2 id="filters-heading">Filtry{activeFilters > 0 && ` (${activeFilters})`}</h2>
        <FilterPanel month={month} area={area} attributes={attributes} filters={filters} onFilters={props.onFilters} />
      </section>
      <section aria-labelledby="options-heading" className="map-options">
        <h2 id="options-heading">Zobrazení v mapě</h2>
        <label>
          <input type="checkbox" checked={props.showRemoved} onChange={(event) => props.onShowRemoved(event.target.checked)} />
          <Swatch colors={REMOVED_COLORS} />
          Zaniklé budovy
        </label>
        {props.showRemoved && (
          <p className="muted">V poslední známé podobě; do počtů platných budov se nezapočítávají.</p>
        )}
        <label>
          <input
            type="checkbox"
            checked={props.showUnknownStart}
            onChange={(event) => props.onShowUnknownStart(event.target.checked)}
          />
          <Swatch colors={UNKNOWN_START_COLORS} />
          Neznámý rok dokončení
        </label>
        <p className="muted">(před zápisem do registru)</p>
      </section>
      <p className="muted">Bod na mapě je budova bez obrysu. Klik na budovu otevře její detail.</p>
    </aside>
  );
}

function Swatch({ colors }: { colors: { fill: string; outline: string } }) {
  return <span className="swatch" style={{ background: colors.fill, borderColor: colors.outline }} aria-hidden />;
}
