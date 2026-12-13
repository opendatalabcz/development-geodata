import { useState } from "react";
import { useJson } from "./useJson";

interface Axis {
  attribute: string;
  label: string;
  numeric: boolean;
  classes: string[];
}

interface Relation {
  x: Axis;
  y: Axis;
  /** One row per class of x, one column per class of y. */
  counts: number[][];
  total: number;
  used: number;
  measure: { name: "cramer_v" | "eta" | "spearman"; value: number } | null;
  min_sample: number;
}

export interface Attribute {
  attribute: string;
  label: string;
}

const EXAMPLES = [
  { label: "Konstrukce × využití", x: "construction_type_code", y: "usage_type_code" },
  { label: "Výtah podle podlaží", x: "floor_count", y: "elevator_code" },
  { label: "Podlaží podle využití", x: "usage_type_code", y: "floor_count" },
  { label: "Plocha × podlaží", x: "built_up_area", y: "floor_count" },
];

const MEASURES = {
  cramer_v: { name: "Cramérovo V", about: "pro dva kategoriální atributy, od 0 do 1" },
  eta: { name: "korelační poměr η", about: "pro číselný a kategoriální atribut, od 0 do 1" },
  spearman: { name: "Spearmanův koeficient ρ", about: "pro dva číselné atributy, od −1 do 1" },
};

const number = (n: number) => n.toLocaleString("cs");
const decimal = (n: number) => n.toLocaleString("cs", { minimumFractionDigits: 2, maximumFractionDigits: 2 });

function percent(part: number, whole: number): string {
  const p = (100 * part) / whole;
  if (part > 0 && p < 1) return "< 1 %";
  return `${Math.round(p)} %`;
}

// one blue, light to dark, by the share in the row; white text from the fifth step
const STEPS = [
  { below: 1, color: "#f5f7f9" },
  { below: 20, color: "#cce3fd" },
  { below: 40, color: "#9dc8f7" },
  { below: 60, color: "#6aabf1" },
  { below: 80, color: "#2370cd" },
  { below: Infinity, color: "#0f4a96" },
];

function cellStyle(share: number) {
  const step = STEPS.findIndex((s) => share < s.below);
  return { background: STEPS[step].color, color: step >= 4 ? "#fff" : undefined };
}

function strength(value: number): string {
  const size = Math.abs(value);
  return size < 0.2 ? "Slabý" : size < 0.4 ? "Středně silný" : "Silný";
}

interface Props {
  /** Query of the page: month and area. */
  query: URLSearchParams;
  attributes: Attribute[];
}

export default function Relations({ query, attributes }: Props) {
  const [pair, setPair] = useState({ x: EXAMPLES[0].x, y: EXAMPLES[0].y });
  const params = new URLSearchParams(query);
  params.set("x", pair.x);
  params.set("y", pair.y);
  const url = `/api/stats/relation?${params}`;
  const { loaded, failed } = useJson<Relation>(url);
  const loading = loaded?.url !== url;

  // choosing the attribute on the other axis swaps the two
  const choose = (axis: "x" | "y", attribute: string) => {
    const other = axis === "x" ? "y" : "x";
    setPair(attribute === pair[other] ? { x: pair.y, y: pair.x } : { ...pair, [axis]: attribute });
  };

  const label = (attribute: string) => attributes.find((a) => a.attribute === attribute)?.label ?? attribute;
  return (
    <figure className="chart relation" id="vztahy-graf">
      <figcaption>
        {label(pair.x)} × {label(pair.y)}
      </figcaption>
      <div className="relation-controls">
        <div className="examples" role="group" aria-label="Příklady">
          <span className="muted">Příklady</span>
          {EXAMPLES.map((e) => (
            <button
              key={e.label}
              type="button"
              aria-pressed={pair.x === e.x && pair.y === e.y}
              onClick={() => setPair({ x: e.x, y: e.y })}
            >
              {e.label}
            </button>
          ))}
        </div>
        <div className="axes">
          <label>
            Řádky
            <select value={pair.x} onChange={(e) => choose("x", e.target.value)}>
              {attributes.map((a) => (
                <option key={a.attribute} value={a.attribute}>
                  {a.label}
                </option>
              ))}
            </select>
          </label>
          <button type="button" title="Prohodit řádky a sloupce" aria-label="Prohodit řádky a sloupce" onClick={() => setPair({ x: pair.y, y: pair.x })}>
            ⇄
          </button>
          <label>
            Sloupce
            <select value={pair.y} onChange={(e) => choose("y", e.target.value)}>
              {attributes.map((a) => (
                <option key={a.attribute} value={a.attribute}>
                  {a.label}
                </option>
              ))}
            </select>
          </label>
        </div>
      </div>

      {failed && <p className="error">Vztah se nepodařilo načíst.</p>}
      {loaded ? (
        <div className={loading ? "loading" : undefined} aria-busy={loading}>
          <RelationTable relation={loaded.data} />
        </div>
      ) : (
        <p className="muted">Načítání…</p>
      )}
    </figure>
  );
}

function RelationTable({ relation }: { relation: Relation }) {
  const { x, y, counts, used, total, measure } = relation;
  const rowTotals = counts.map((row) => row.reduce((a, b) => a + b, 0));
  return (
    <>
      <p className="muted chart-note">
        Procenta po řádcích. Vstupuje {number(used)} z {number(total)} budov, které mají vyplněné oba atributy;
        hodnoty „nezjištěno“ jsou vynechané.
      </p>
      {used === 0 ? (
        <p className="muted">Žádná budova nemá vyplněné oba atributy.</p>
      ) : (
        <>
          <div className="heatmap-scroll">
            <table className="heatmap">
              <thead>
                <tr>
                  <td />
                  <th scope="colgroup" colSpan={y.classes.length} className="axis-label">
                    {y.label}
                  </th>
                </tr>
                <tr>
                  <th scope="col" className="corner axis-label">
                    {x.label}
                  </th>
                  {y.classes.map((c) => (
                    <th key={c} scope="col">
                      {c}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {counts.map((row, i) => (
                  <tr key={x.classes[i]}>
                    <th scope="row">
                      {x.classes[i]}
                      <span className="muted">n = {number(rowTotals[i])}</span>
                    </th>
                    {row.map((count, j) => (
                      <td
                        key={y.classes[j]}
                        style={cellStyle((100 * count) / rowTotals[i])}
                        title={`${x.classes[i]} · ${y.classes[j]}: ${percent(count, rowTotals[i])} (${number(count)} z ${number(rowTotals[i])})`}
                      >
                        <b>{percent(count, rowTotals[i])}</b>
                        <span>{number(count)}</span>
                      </td>
                    ))}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <Measure relation={relation} />
        </>
      )}
    </>
  );
}

function Measure({ relation }: { relation: Relation }) {
  const { measure, used, min_sample: minSample } = relation;
  if (!measure) {
    return (
      <p className="muted measure">
        Míra vztahu se neukazuje:{" "}
        {used < minSample
          ? `vstupuje jen ${number(used)} budov, potřeba je aspoň ${number(minSample)}.`
          : "jeden z atributů má v oblasti jen jednu hodnotu."}
      </p>
    );
  }
  const about = MEASURES[measure.name];
  const direction = measure.name === "spearman" && Math.abs(measure.value) >= 0.2 ? (measure.value > 0 ? " kladný" : " záporný") : "";
  return (
    <div className="measure">
      <strong>
        {strength(measure.value)}
        {direction} vztah
      </strong>
      <span className="measure-bar" aria-hidden="true">
        <span style={{ width: `${100 * Math.min(1, Math.abs(measure.value))}%` }} />
      </span>
      <span className="muted">
        {about.name} = {decimal(measure.value)} ({about.about})
      </span>
    </div>
  );
}
