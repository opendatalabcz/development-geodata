import { classColors, type Coloring } from "./coloring";

const number = (n: number) => n.toLocaleString("cs");

interface Props {
  title: string;
  coloring: Coloring;
  /** Buildings in each class, null while they load. */
  classCounts: { total: number; in_view: number }[] | null;
  onToggleClass: (label: string) => void;
}

/** Legend of the colouring, laid over a corner of the map. */
export default function MapLegend({ title, coloring, classCounts, onToggleClass }: Props) {
  const colors = classColors(coloring.classes);
  return (
    <section className="map-legend" aria-label="Legenda">
      <table className="legend">
        <thead>
          <tr>
            <th>{title}</th>
            <th>celkem</th>
            <th>výřez</th>
          </tr>
        </thead>
        <tbody>
          {coloring.classes.map((c, i) => {
            const hidden = coloring.hidden.includes(c.label);
            return (
              <tr key={c.label} className={hidden ? "hidden" : undefined}>
                <td>
                  <button aria-pressed={!hidden} onClick={() => onToggleClass(c.label)}>
                    <span className="swatch" style={{ background: hidden ? "transparent" : colors[i] }} />
                    {c.label}
                  </button>
                </td>
                <td>{classCounts ? number(classCounts[i].total) : ""}</td>
                <td>{classCounts ? number(classCounts[i].in_view) : ""}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="muted">Klik na třídu ji v mapě skryje nebo zobrazí.</p>
    </section>
  );
}
