import ConstructionCharts, { type Construction } from "./ConstructionCharts";
import Relations from "./Relations";
import { areaName, type Area } from "./SearchBox";
import { formatMonth, type DatasetRange, type Month } from "./timeline";
import { useJson } from "./useJson";

interface Known {
  value: number | null;
  known: number;
}

interface Snapshot {
  count: number;
  mean_area: Known;
  median_floors: Known;
  units: Known;
}

interface Summary {
  month: Month;
  current: Snapshot;
  year_before: Snapshot | null;
  last_year: { new: number; removed: number };
  removed_known: boolean;
}

interface ChartClass {
  label: string;
  role: "value" | "interval" | "other" | "undetermined";
  count: number;
}

interface Distribution {
  attribute: string;
  label: string;
  numeric: boolean;
  classes: ChartClass[];
  missing: number;
}

const number = (n: number) => n.toLocaleString("cs");
const decimal = (n: number) => n.toLocaleString("cs", { maximumFractionDigits: 1 });

function percent(part: number, whole: number): string {
  if (whole === 0) return "–";
  const p = (100 * part) / whole;
  if (part > 0 && p < 1) return "< 1 %";
  return `${Math.round(p)} %`;
}

interface Props {
  month: Month;
  range: DatasetRange;
  area: Area | null;
  /** The address names an area that is still being looked up. */
  areaLoading: boolean;
}

export default function AnalysisPage({ month, range, area, areaLoading }: Props) {
  const query = new URLSearchParams({ month: String(month) });
  if (area) query.set("area", `${area.kind}:${area.code}`);
  // nothing is computed until an area is chosen
  const summary = useJson<Summary>(area && `/api/stats/summary?${query}`);
  const charts = useJson<Distribution[]>(area && `/api/stats/distributions?${query}`);
  const construction = useJson<Construction>(area && `/api/stats/construction?${query}`);
  const current = `?${query}`;
  const loading = [summary, charts, construction].some((r) => !r.loaded?.url.endsWith(current));
  const failed = summary.failed || charts.failed || construction.failed;

  const sections = [
    { id: "souhrn", label: "Souhrn" },
    {
      id: "rozdeleni",
      label: "Rozdělení atributů",
      children: (charts.loaded?.data ?? []).map((c) => ({ id: `rozdeleni-${c.attribute}`, label: c.label })),
    },
    {
      id: "vystavba",
      label: "Výstavba v čase",
      children: [
        { id: "vystavba-vyuziti", label: "Vývoj způsobů využití" },
        { id: "vystavba-konstrukce", label: "Konstrukce podle období" },
        { id: "vystavba-tempo", label: "Tempo výstavby" },
      ],
    },
    { id: "vztahy", label: "Vztahy mezi atributy" },
    { id: "uplnost", label: "Úplnost dat" },
  ];

  if (!area) {
    return (
      <main className="page analysis">
        <div className="analysis-main">
          <h2>Analýza oblasti</h2>
          {areaLoading ? (
            <p className="muted">Načítání…</p>
          ) : (
            <p className="empty">Vyberte oblast: vyhledejte obec nebo část obce v horní liště.</p>
          )}
        </div>
      </main>
    );
  }

  return (
    <main className="page analysis">
      <div className="analysis-main">
        <p className="area-line">
          <strong>{areaName(area)}</strong>
          <span className="muted"> · {area.kind === "municipality" ? "obec" : "část obce"}</span>
          <span className="muted"> · k datu {formatMonth(month, range)}</span>
        </p>
        <p className="muted">
          Analyzovanou oblast lze vybrat vyhledáním v horní liště, datum posuvníkem dole.
          <br />
          Počítají se budovy platné k vybranému datu.
        </p>
        {failed && <p className="error">Statistiky se nepodařilo načíst.</p>}

        <div className={loading ? "analysis-body loading" : "analysis-body"} aria-busy={loading}>
          <section id="souhrn">
            <h3>Souhrn</h3>
            {summary.loaded ? <SummaryCards summary={summary.loaded.data} range={range} /> : <p className="muted">Načítání…</p>}
          </section>

          <section id="rozdeleni">
            <h3>Rozdělení atributů</h3>
            <p className="muted">Procenta jsou z budov, u kterých je hodnota vyplněná.</p>
            {charts.loaded ? (
              <div className="charts">
                {charts.loaded.data.map((chart) => (
                  <DistributionChart key={chart.attribute} chart={chart} />
                ))}
              </div>
            ) : (
              <p className="muted">Načítání…</p>
            )}
          </section>

          <section id="vystavba">
            <h3>Výstavba v čase</h3>
            {construction.loaded ? (
              <div className="charts single">
                <ConstructionCharts data={construction.loaded.data} />
              </div>
            ) : (
              <p className="muted">Načítání…</p>
            )}
          </section>

          <section id="vztahy">
            <h3>Vztahy mezi atributy</h3>
            {charts.loaded ? (
              <Relations query={query} attributes={charts.loaded.data} />
            ) : (
              <p className="muted">Načítání…</p>
            )}
          </section>

          <section id="uplnost">
            <h3>Úplnost dat</h3>
            {charts.loaded ? <CompletenessChart charts={charts.loaded.data} /> : <p className="muted">Načítání…</p>}
          </section>
        </div>
      </div>

      <nav className="toc" aria-label="Obsah">
        <h3>Obsah</h3>
        <ul>
          {sections.map((s) => (
            <li key={s.id}>
              <TocLink id={s.id} label={s.label} />
              {s.children && s.children.length > 0 && (
                <ul>
                  {s.children.map((c) => (
                    <li key={c.id}>
                      <TocLink id={c.id} label={c.label} />
                    </li>
                  ))}
                </ul>
              )}
            </li>
          ))}
        </ul>
      </nav>
    </main>
  );
}

/** Scrolls to the section without changing the address, which belongs to the page. */
function TocLink({ id, label }: { id: string; label: string }) {
  return (
    <a
      href={`#${id}`}
      onClick={(event) => {
        event.preventDefault();
        document.getElementById(id)?.scrollIntoView({ behavior: "smooth", block: "start" });
      }}
    >
      {label}
    </a>
  );
}

function SummaryCards({ summary, range }: { summary: Summary; range: DatasetRange }) {
  const { current, year_before: before, last_year: lastYear } = summary;
  const acrossFirstSnapshot = summary.month >= range.first_snapshot_month && summary.month - 12 < range.first_snapshot_month;
  const net = lastYear.new - lastYear.removed;
  return (
    <>
      <div className="cards">
        <Card label="Počet budov" value={number(current.count)} change={before && change(current.count, before.count, number)} />
        <Card
          label="Ø zastavěná plocha"
          value={current.mean_area.value === null ? "–" : `${number(Math.round(current.mean_area.value))} m²`}
          change={before && change(current.mean_area.value, before.mean_area.value, (n) => `${number(Math.round(n))} m²`)}
          known={current.mean_area.known}
          count={current.count}
        />
        <Card
          label="Medián podlaží"
          value={current.median_floors.value === null ? "–" : decimal(current.median_floors.value)}
          change={before && change(current.median_floors.value, before.median_floors.value, decimal)}
          known={current.median_floors.known}
          count={current.count}
        />
        <Card
          label="Bytů celkem"
          value={current.units.value === null ? "–" : number(current.units.value)}
          change={before && change(current.units.value, before.units.value, number)}
          known={current.units.known}
          count={current.count}
        />
        <div className="card">
          <div className="card-label">Nové / zaniklé</div>
          <div className="card-value">
            + {number(lastYear.new)} / − {number(lastYear.removed)}
          </div>
          <div className="card-change">
            čistě {net > 0 ? "+" : net < 0 ? "−" : ""}
            {number(Math.abs(net))}
          </div>
          <div className="card-note">
            za posledních 12 měsíců
            {!summary.removed_known && `; zaniklé jsou známé až od ${formatMonth(range.first_snapshot_month, range)}`}
          </div>
        </div>
      </div>
      {acrossFirstSnapshot && (
        <p className="muted">
          Změny za rok se neukazují: před {formatMonth(range.first_snapshot_month, range)} nejsou započítané budovy
          bez roku dokončení, rozdíl by byl hlavně v nich.
        </p>
      )}
    </>
  );
}

/** Text of the change against the year before, e.g. "▲ 13 za rok"; null when it cannot be computed. */
function change(now: number | null, before: number | null, format: (n: number) => string): string | null {
  if (now === null || before === null) return null;
  const difference = now - before;
  const shown = format(Math.abs(difference));
  if (shown === format(0)) return "beze změny za rok";
  return `${difference > 0 ? "▲" : "▼"} ${shown} za rok`;
}

interface CardProps {
  label: string;
  value: string;
  change: string | null;
  known?: number;
  count?: number;
}

function Card({ label, value, change, known, count }: CardProps) {
  return (
    <div className="card">
      <div className="card-label">{label}</div>
      <div className="card-value">{value}</div>
      {change && <div className="card-change">{change}</div>}
      {known !== undefined && count !== undefined && known < count && (
        <div className="card-note">
          vyplněno v {number(known)} z {number(count)}
        </div>
      )}
    </div>
  );
}

/** Order of the bars: intervals keep theirs; values go from the most frequent, "ostatní" and the
 * undetermined ones last. */
function ordered(chart: Distribution): ChartClass[] {
  if (chart.numeric) return chart.classes;
  const rank = { value: 0, interval: 0, other: 1, undetermined: 2 };
  return [...chart.classes].sort((a, b) => rank[a.role] - rank[b.role] || b.count - a.count);
}

function DistributionChart({ chart }: { chart: Distribution }) {
  const known = chart.classes.reduce((sum, c) => sum + c.count, 0);
  const total = known + chart.missing;
  const largest = Math.max(1, ...chart.classes.map((c) => c.count));
  return (
    <figure className="chart" id={`rozdeleni-${chart.attribute}`}>
      <figcaption>{chart.label}</figcaption>
      <table className="bars">
        <tbody>
          {ordered(chart).map((c) => (
            <tr key={c.label}>
              <th scope="row">{c.label}</th>
              <td className="bar-cell">
                <span
                  className={c.role === "other" || c.role === "undetermined" ? "bar bar-rest" : "bar"}
                  style={{ width: `${(100 * c.count) / largest}%` }}
                />
              </td>
              <td className="bar-value">
                {percent(c.count, known)} <span className="muted">({number(c.count)})</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="muted chart-note">
        Vyplněno: {number(known)} z {number(total)} budov ({percent(known, total)}), {number(chart.missing)} nevyplněno.
      </p>
    </figure>
  );
}

const COMPLETENESS_PARTS = [
  { key: "known", label: "vyplněno", className: "part-known" },
  { key: "undetermined", label: "uvedeno jako nezjištěno", className: "part-undetermined" },
  { key: "missing", label: "nevyplněno", className: "part-missing" },
] as const;

/** For every attribute, how many buildings have a value, how many have one saying it is not known
 * (such as "nezjištěno") and how many have none; the best filled attributes first. */
function CompletenessChart({ charts }: { charts: Distribution[] }) {
  const rows = charts
    .map((chart) => {
      const undetermined = chart.classes.filter((c) => c.role === "undetermined").reduce((sum, c) => sum + c.count, 0);
      const known = chart.classes.reduce((sum, c) => sum + c.count, 0) - undetermined;
      return { attribute: chart.attribute, label: chart.label, known, undetermined, missing: chart.missing, total: known + undetermined + chart.missing };
    })
    .sort((a, b) => b.known / (b.total || 1) - a.known / (a.total || 1));
  const parts = COMPLETENESS_PARTS.filter((part) => part.key !== "undetermined" || rows.some((r) => r.undetermined > 0));
  return (
    <figure className="chart completeness" id="uplnost-graf">
      <figcaption>Vyplněnost atributů</figcaption>
      <ul className="chart-legend">
        {parts.map((part) => (
          <li key={part.key}>
            <span className={`swatch ${part.className}`} />
            {part.label}
          </li>
        ))}
      </ul>
      <table className="bars">
        <tbody>
          {rows.map((row) => (
            <tr key={row.attribute}>
              <th scope="row">{row.label}</th>
              <td className="bar-cell">
                <span className="stacked-bar">
                  {parts.map(
                    (part) =>
                      row[part.key] > 0 && (
                        <span
                          key={part.key}
                          className={part.className}
                          // grows by its count, so the 2px gaps do not push the bar past its cell
                          style={{ flex: `${row[part.key]} 1 0` }}
                          title={`${row.label} – ${part.label}: ${percent(row[part.key], row.total)} (${number(row[part.key])})`}
                        />
                      ),
                  )}
                </span>
              </td>
              <td className="bar-value">
                {percent(row.known, row.total)} <span className="muted">({number(row.known)})</span>
              </td>
            </tr>
          ))}
        </tbody>
      </table>
      <details className="chart-table">
        <summary>Tabulka</summary>
        <table>
          <thead>
            <tr>
              <th scope="col">Atribut</th>
              {parts.map((part) => (
                <th key={part.key} scope="col">
                  {part.label}
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row) => (
              <tr key={row.attribute}>
                <th scope="row">{row.label}</th>
                {parts.map((part) => (
                  <td key={part.key}>
                    {percent(row[part.key], row.total)} ({number(row[part.key])})
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      </details>
    </figure>
  );
}
