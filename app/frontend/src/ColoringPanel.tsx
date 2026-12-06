import { classColors, classesKey, type Attribute, type Coloring, type Method } from "./coloring";
import { formatMonth, type DatasetRange, type Month } from "./timeline";
import { useJson } from "./useJson";

/** Map view in degrees. */
export interface View {
  west: number;
  south: number;
  east: number;
  north: number;
}

interface Counts {
  total: number;
  in_view: number;
  without_location: number;
  classes: { total: number; in_view: number }[] | null;
}

const number = (n: number) => n.toLocaleString("cs");

interface Props {
  month: Month;
  range: DatasetRange;
  view: View | null;
  attribute: string | null;
  method: Method;
  coloring: Coloring | null;
  classesFailed: boolean;
  onAttribute: (attribute: string | null) => void;
  onMethod: (method: Method) => void;
  onToggleClass: (label: string) => void;
}

export default function ColoringPanel(props: Props) {
  const { month, range, view, attribute, method, coloring, classesFailed, onAttribute, onMethod, onToggleClass } = props;
  const attributes = useJson<Attribute[]>("/api/attributes");
  const chosen = attributes.loaded?.data.find((a) => a.name === attribute);

  const query = new URLSearchParams({ month: String(month) });
  if (view) for (const [side, degrees] of Object.entries(view)) query.set(side, String(degrees));
  if (attribute) {
    query.set("attribute", attribute);
    query.set("method", method);
  }
  const counts = useJson<Counts>(view && `/api/map/counts?${query}`);
  const current = counts.loaded?.data;
  // the counts and the classes load separately, so for a moment they can belong to different classes
  const classCounts = coloring && counts.loaded && classesKey(counts.loaded.url) === coloring.key ? counts.loaded.data.classes : null;

  const colors = coloring ? classColors(coloring.classes) : [];
  const filled = current && classCounts ? current.total - classCounts[classCounts.length - 1].total : null;

  return (
    <aside className="panel coloring" aria-label="Obarvení mapy">
      <p className="summary">
        {current ? (
          <>
            <strong>{number(current.total)}</strong> platných budov, {number(current.in_view)} ve výřezu
          </>
        ) : (
          "Načítání…"
        )}
        <br />
        <span className="muted">k datu {formatMonth(month, range)}</span>
        {current && current.without_location > 0 && (
          <>
            <br />
            <span className="muted">{number(current.without_location)} z nich nemá v registru polohu a na mapě není</span>
          </>
        )}
      </p>
      {(attributes.failed || counts.failed || classesFailed) && <p className="notice">Údaje se nepodařilo načíst.</p>}

      <label>
        Obarvit podle
        <select value={attribute ?? ""} onChange={(event) => onAttribute(event.target.value || null)}>
          <option value="">— bez obarvení —</option>
          {attributes.loaded?.data.map((a) => (
            <option key={a.name} value={a.name}>
              {a.label}
            </option>
          ))}
        </select>
      </label>
      {current && filled !== null && current.total > 0 && (
        <p className="muted">
          Vyplněno u {number(filled)} z {number(current.total)} budov ({Math.round((100 * filled) / current.total)} %)
        </p>
      )}

      {chosen?.numeric && (
        <fieldset>
          <legend>Rozdělení do tříd</legend>
          <label title="Meze jsou předem dané a stejné ve všech datech, takže barvy lze porovnávat v čase.">
            <input type="radio" name="method" checked={method === "fixed"} onChange={() => onMethod("fixed")} />
            Pevné intervaly
          </label>
          <label title="Meze se počítají z budov platných k vybranému datu tak, aby v každé třídě byl podobný počet budov.">
            <input type="radio" name="method" checked={method === "quantiles"} onChange={() => onMethod("quantiles")} />
            Kvantily
          </label>
        </fieldset>
      )}

      {coloring && (
        <>
          <table className="legend">
            <thead>
              <tr>
                <th>Legenda</th>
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
        </>
      )}
      <p className="muted">Bod na mapě je budova bez obrysu. Klik na budovu otevře její detail.</p>
    </aside>
  );
}
