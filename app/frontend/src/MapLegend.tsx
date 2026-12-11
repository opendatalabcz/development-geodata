import { classColors, type Coloring } from "./coloring";
import { MATCH, NO_MATCH, STATE_LABELS, UNDETERMINED, type FilterState } from "./filters";
import { FILTER_COLORS, MATCH_OUTLINE } from "./mapStyle";

const number = (n: number) => n.toLocaleString("cs");

type Count = { total: number; in_view: number };

interface Props {
  /** Label of the colouring attribute. */
  title: string | null;
  coloring: Coloring | null;
  /** Buildings in each class, null while they load; with filters only the matching ones. */
  classCounts: Count[] | null;
  filtered: boolean;
  /** Heading of the first count column: the whole data, or the chosen area. */
  totalLabel: string;
  /** Buildings in each filter state, null while they load. */
  states: Count[] | null;
  hiddenStates: FilterState[];
  onToggleClass: (label: string) => void;
  onToggleState: (state: FilterState) => void;
}

interface RowProps {
  label: string;
  fill: string;
  stroke?: string;
  count: Count | null | undefined;
  hidden: boolean;
  onToggle: () => void;
}

function Row({ label, fill, stroke, count, hidden, onToggle }: RowProps) {
  return (
    <tr className={hidden ? "hidden" : undefined}>
      <td>
        <button aria-pressed={!hidden} onClick={onToggle}>
          <span className="swatch" style={{ background: hidden ? "transparent" : fill, borderColor: stroke, borderWidth: stroke ? 2 : undefined }} />
          {label}
        </button>
      </td>
      <td>{count ? number(count.total) : ""}</td>
      <td>{count ? number(count.in_view) : ""}</td>
    </tr>
  );
}

function Heading({ label, count }: { label: string; count?: Count | null }) {
  return (
    <tr className="group">
      <th>{label}</th>
      <td>{count ? number(count.total) : ""}</td>
      <td>{count ? number(count.in_view) : ""}</td>
    </tr>
  );
}

/** Legend of the colouring and the filters, laid over a corner of the map. */
export default function MapLegend(props: Props) {
  const { title, coloring, classCounts, filtered, totalLabel, states, hiddenStates, onToggleClass, onToggleState } = props;
  const colors = coloring ? classColors(coloring.classes, filtered) : [];
  const classRows = coloring?.classes.map((c, i) => (
    <Row
      key={c.label}
      label={c.label}
      fill={colors[i]}
      stroke={filtered ? MATCH_OUTLINE : undefined}
      count={classCounts?.[i]}
      hidden={coloring.hidden.includes(c.label)}
      onToggle={() => onToggleClass(c.label)}
    />
  ));
  const stateRow = (state: FilterState) => (
    <Row
      key={state}
      label={STATE_LABELS[state]}
      fill={FILTER_COLORS[state].fill}
      stroke={FILTER_COLORS[state].outline}
      count={states?.[state]}
      hidden={hiddenStates.includes(state)}
      onToggle={() => onToggleState(state)}
    />
  );

  return (
    <section className="map-legend" aria-label="Legenda">
      <table className="legend">
        <thead>
          <tr>
            {/* coloured and filtered: the column labels get a row of their own above the matches */}
            <th>{filtered && coloring ? "" : coloring ? title : "Filtry"}</th>
            <th>{totalLabel}</th>
            <th>výřez</th>
          </tr>
        </thead>
        <tbody>
          {!filtered && classRows}
          {filtered && !coloring && [MATCH, UNDETERMINED, NO_MATCH].map((state) => stateRow(state as FilterState))}
          {filtered && coloring && (
            <>
              <Heading label="Odpovídá filtrům" count={states?.[MATCH]} />
              <Heading label={title ?? ""} />
              {classRows}
              <Heading label="Ostatní" />
              {stateRow(UNDETERMINED)}
              {stateRow(NO_MATCH)}
            </>
          )}
        </tbody>
      </table>
      {filtered && <p className="muted">Nelze určit: některá hodnota chybí a známé hodnoty filtrům neodporují.</p>}
      <p className="muted">Klik na řádek ho v mapě skryje nebo zobrazí.</p>
    </section>
  );
}
