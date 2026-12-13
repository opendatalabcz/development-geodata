import { useEffect, useMemo, useState } from "react";
import BuildingDetail, { formatValue, GEOMETRY_NAMES, LABELS } from "./BuildingDetail";
import type { Focus } from "./BuildingsMap";
import Chart, { TEXT, type ChartOption } from "./Chart";
import ChangesMap, { CLASS_COLORS, type ChangeClass } from "./ChangesMap";
import { areaName, type Area } from "./SearchBox";
import { formatMonth, type DatasetRange, type Month } from "./timeline";
import { useJson } from "./useJson";

/** Months `start` to `end`, both included. */
export interface Period {
  start: Month;
  end: Month;
}

const CHANGE_COLORS = { new: CLASS_COLORS.new.fill, removed: CLASS_COLORS.removed.fill, changed: CLASS_COLORS.changed.fill };

interface Timeline {
  first_month: Month;
  new: number[];
  removed: number[];
  changed: number[];
}

/** "new", "removed", an attribute as in the building detail, or "geometry". */
type Kind = string;

const KIND_LABELS: Record<string, string> = { new: "Nové v registru", removed: "Zaniklé", ...LABELS, geometry: "Geometrie" };

export interface ChangeItem {
  kind: Kind;
  month: Month;
  code: number;
  house_numbers: string[];
  usage: string | null;
  center: [number, number] | null;
  before?: string | number | null;
  after?: string | number | null;
}

interface ChangeList {
  from: Month;
  to: Month;
  /** Rows of each class of the map. */
  counts: { new: number; removed: number; changed: number };
  /** Buildings the map shows as changed. */
  changed: number;
  listed: number;
  offset: number;
  items: ChangeItem[];
}

const number = (n: number) => n.toLocaleString("cs");
const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);
const MONTH_NAMES = ["leden", "únor", "březen", "duben", "květen", "červen", "červenec", "srpen", "září", "říjen", "listopad", "prosinec"];

/** The first month with changes: the first snapshot has nothing to compare with. */
export const firstChangeMonth = (range: DatasetRange) => range.first_snapshot_month + 1;

/** The last month of the data. */
export function defaultPeriod(range: DatasetRange): Period {
  return { start: range.last_snapshot_month, end: range.last_snapshot_month };
}

/** A month chosen as a month and a year; a year without the chosen month in the data takes its
 * nearest month. */
function MonthChoice({
  label,
  value,
  first,
  last,
  onChange,
}: {
  label: string;
  value: Month;
  first: Month;
  last: Month;
  onChange: (m: Month) => void;
}) {
  const year = Math.floor(value / 12);
  const years: number[] = [];
  for (let y = Math.floor(first / 12); y <= Math.floor(last / 12); y++) years.push(y);
  const clamp = (m: Month) => Math.min(Math.max(m, first), last);
  return (
    <span className="month-choice" role="group" aria-label={label}>
      {label}
      <select aria-label={`${label} – měsíc`} value={value % 12} onChange={(e) => onChange(year * 12 + Number(e.target.value))}>
        {MONTH_NAMES.map((name, i) => (
          <option key={name} value={i} disabled={year * 12 + i < first || year * 12 + i > last}>
            {name}
          </option>
        ))}
      </select>
      <select aria-label={`${label} – rok`} value={year} onChange={(e) => onChange(clamp(Number(e.target.value) * 12 + (value % 12)))}>
        {years.map((y) => (
          <option key={y} value={y}>
            {y}
          </option>
        ))}
      </select>
    </span>
  );
}

interface Props {
  range: DatasetRange;
  area: Area | null;
  areaLoading: boolean;
  period: Period;
  onPeriod: (period: Period) => void;
}

// classes of the map that have rows in the list
const LISTED: ChangeClass[] = ["new", "removed", "changed"];

export default function ChangesPage({ range, area, areaLoading, period, onPeriod }: Props) {
  const [hidden, setHidden] = useState<ChangeClass[]>([]);
  const areaQuery = area ? `area=${area.kind}:${area.code}` : "";
  const timeline = useJson<Timeline>(areaLoading ? null : `/api/changes/timeline?${areaQuery}`);
  const query = new URLSearchParams({ start: String(period.start), end: String(period.end) });
  if (area) query.set("area", `${area.kind}:${area.code}`);
  // the list shows what the map shows
  query.set("classes", LISTED.filter((c) => !hidden.includes(c)).join(","));
  const list = useJson<ChangeList>(areaLoading ? null : `/api/changes/list?${query}`);
  const current = list.loaded?.url.endsWith(`?${query}`) ? list.loaded.data : null;
  const timelineCurrent = timeline.loaded?.url.endsWith(`?${areaQuery}`) ? timeline.loaded.data : null;
  const first = firstChangeMonth(range);
  const last = range.last_snapshot_month;

  // the building whose detail is open, and the month its detail shows
  const [selected, setSelected] = useState<{ code: number; month: Month } | null>(null);
  const [focus, setFocus] = useState<Focus | null>(null);
  useEffect(() => {
    if (area) setFocus({ bbox: area.bbox });
  }, [area?.kind, area?.code]);

  const select = (code: number, month: Month, center?: [number, number] | null) => {
    setSelected({ code, month });
    if (center) setFocus({ center });
  };

  return (
    <main className="changes-view">
      <div className="changes-toolbar">
        <span className="area-line">
          <strong>{area ? areaName(area) : "Všechny obce v datech"}</strong>
          {area && <span className="muted"> · {area.kind === "municipality" ? "obec" : "část obce"}</span>}
        </span>
        <div className="period" role="group" aria-label="Období">
          <MonthChoice
            label="Od"
            value={period.start}
            first={first}
            last={last}
            // a start after the end moves the end with it
            onChange={(m) => onPeriod({ start: m, end: Math.max(m, period.end) })}
          />
          <MonthChoice
            label="do"
            value={period.end}
            first={first}
            last={last}
            onChange={(m) => onPeriod({ start: Math.min(m, period.start), end: m })}
          />
        </div>
      </div>

      <div className="changes-body">
        <div className="changes-main">
          <ChangesMap
            period={period}
            hidden={hidden}
            selectedCode={selected?.code ?? null}
            focus={focus}
            onSelect={(code, month) => select(code, month)}
          >
            <ChangesLegend
              counts={current && { new: current.counts.new, removed: current.counts.removed, changed: current.changed }}
              area={area}
              hidden={hidden}
              onToggle={(c) => setHidden((h) => (h.includes(c) ? h.filter((x) => x !== c) : [...h, c]))}
            />
          </ChangesMap>
          <section className="changes-timeline" aria-label="Nové a zaniklé stavby po měsících">
            <h3>Nové a zaniklé stavby po měsících</h3>
            {timeline.failed && <p className="error">Časovou osu se nepodařilo načíst.</p>}
            {timelineCurrent ? (
              <ChangesTimeline data={timelineCurrent} range={range} period={period} />
            ) : (
              !timeline.failed && <p className="muted">Načítání…</p>
            )}
            <p className="chart-note muted">
              Zvýrazněné je zvolené období. Změny se počítají mezi měsíčními snímky registru, první měsíc se změnami
              je {formatMonth(first, range)}.
            </p>
          </section>
        </div>

        {selected && (
          <BuildingDetail
            key={selected.code}
            code={selected.code}
            month={selected.month}
            range={range}
            onGoToMonth={(month) => setSelected({ ...selected, month })}
            onClose={() => setSelected(null)}
          />
        )}
        {/* hidden rather than unmounted, so the loaded pages and the scroll stay */}
        <aside className="panel changes-panel" hidden={selected !== null} aria-label="Seznam změn">
          <h3>
            Seznam změn{" "}
            <span className="muted period-label">
              {formatMonth(period.start, range)} – {formatMonth(period.end, range)}
            </span>
          </h3>
          {list.failed && <p className="error">Seznam změn se nepodařilo načíst.</p>}
          {current ? (
            <>
              <p className="muted chart-note">
                Seznam ukazuje druhy změn zapnuté v legendě mapy. U změněné budovy je řádek za každý údaj, ve kterém
                jednu hodnotu nahradila jiná; doplnění chybějící hodnoty je vidět v detailu budovy.
              </p>
              <ChangeRows
                key={list.loaded!.url}
                first={current}
                url={list.loaded!.url}
                range={range}
                onItem={(item) => select(item.code, item.kind === "removed" ? item.month - 1 : item.month, item.center)}
              />
            </>
          ) : (
            !list.failed && <p className="muted">Načítání…</p>
          )}
        </aside>
      </div>
    </main>
  );
}

const CLASS_LABELS: Record<ChangeClass, string> = {
  new: "nové v registru",
  removed: "zaniklé stavby",
  changed: "změněné stavby",
  unchanged: "beze změny",
};

function ChangesLegend({
  counts,
  area,
  hidden,
  onToggle,
}: {
  counts: { new: number; removed: number; changed: number } | null;
  area: Area | null;
  hidden: ChangeClass[];
  onToggle: (c: ChangeClass) => void;
}) {
  return (
    <div className="map-legend changes-legend">
      <table className="legend">
        <thead>
          <tr>
            <th>Změna v období</th>
            <th>{area ? (area.kind === "municipality" ? "obec" : "část obce") : "celkem"}</th>
          </tr>
        </thead>
        <tbody>
          {(Object.keys(CLASS_LABELS) as ChangeClass[]).map((c) => {
            const off = hidden.includes(c);
            const count = c === "unchanged" ? null : counts?.[c];
            return (
              <tr key={c} className={off ? "hidden" : undefined}>
                <td>
                  <button aria-pressed={!off} onClick={() => onToggle(c)}>
                    <span
                      className="swatch"
                      style={{ background: off ? "transparent" : CLASS_COLORS[c].fill, borderColor: CLASS_COLORS[c].outline }}
                    />
                    {CLASS_LABELS[c]}
                  </button>
                </td>
                <td>{count === undefined ? "…" : count === null ? "" : number(count)}</td>
              </tr>
            );
          })}
        </tbody>
      </table>
      <p className="muted">Klik na řádek skryje nebo ukáže budovy na mapě i v seznamu. Budova se ukazuje v podobě na konci období.</p>
    </div>
  );
}

const kindColor = (kind: Kind) => (kind === "new" || kind === "removed" ? kind : "changed");

function Swatch({ color }: { color: string }) {
  return <span className="swatch" style={{ background: color }} aria-hidden />;
}

/** The first page of the list and the pages loaded after it with "Načíst další". */
function ChangeRows({
  first,
  url,
  range,
  onItem,
}: {
  first: ChangeList;
  url: string;
  range: DatasetRange;
  onItem: (item: ChangeItem) => void;
}) {
  const [more, setMore] = useState<ChangeItem[]>([]);
  const [loading, setLoading] = useState(false);
  const [failed, setFailed] = useState(false);
  const items = [...first.items, ...more];

  const loadMore = () => {
    setLoading(true);
    setFailed(false);
    fetch(`${url}&offset=${items.length}`)
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json() as Promise<ChangeList>;
      })
      .then((page) => setMore((loaded) => [...loaded, ...page.items]))
      .catch(() => setFailed(true))
      .finally(() => setLoading(false));
  };

  if (items.length === 0) {
    const text = first.listed === 0 && sum(Object.values(first.counts)) > 0
      ? "Všechny druhy změn v seznamu jsou v legendě mapy skryté."
      : "V tomto období se v oblasti nic nezměnilo.";
    return <p className="empty">{text}</p>;
  }
  return (
    <>
      <ul className="change-list">
        {items.map((item) => (
          <li key={`${item.kind}-${item.code}-${item.month}`}>
            <button onClick={() => onItem(item)}>
              <Swatch color={CHANGE_COLORS[kindColor(item.kind)]} />
              <span className="change-text">
                <span className="change-title">{title(item)}</span>
                <span className="muted">
                  {formatMonth(item.month, range)} ·{" "}
                  {item.house_numbers.length > 0 ? `č.p./č.ev. ${item.house_numbers.join(", ")}` : `kód ${item.code}`}
                </span>
              </span>
              <span className="chevron" aria-hidden>
                ›
              </span>
            </button>
          </li>
        ))}
      </ul>
      <p className="muted chart-note">
        Zobrazeno {number(items.length)} z {number(first.listed)}.
        {items.length < first.listed && (
          <>
            {" "}
            <button className="more" onClick={loadMore} disabled={loading}>
              {loading ? "Načítání…" : "Načíst další"}
            </button>
          </>
        )}
        {failed && <span className="error"> Další změny se nepodařilo načíst.</span>}
      </p>
    </>
  );
}

function title(item: ChangeItem): string {
  const usage = item.usage ?? "využití nevyplněno";
  if (item.kind === "new") return `Nová – ${usage}`;
  if (item.kind === "removed") return `Zaniklá – ${usage}`;
  if (item.kind === "geometry") {
    const name = (kind: unknown) => GEOMETRY_NAMES[kind as keyof typeof GEOMETRY_NAMES] ?? String(kind);
    if (item.before !== item.after) return `Geometrie: ${name(item.before)} → ${name(item.after)}`;
    return item.after === "point" ? "Posun bodu" : "Změna obrysu";
  }
  const value = (v: string | number | null | undefined) => formatValue(item.kind, v ?? null);
  return `${KIND_LABELS[item.kind] ?? item.kind}: ${value(item.before)} → ${value(item.after)}`;
}

/** Monthly bars of new buildings above the axis and removed ones below it, with the chosen period
 * highlighted. */
function ChangesTimeline({
  data,
  range,
  period,
}: {
  data: Timeline;
  range: DatasetRange;
  period: Period;
}) {
  const months = data.new.map((_, i) => data.first_month + i);
  const labels = months.map((m) => formatMonth(m, range));
  const low = period.start - data.first_month;
  const high = period.end - data.first_month;

  const option = useMemo<ChartOption>(() => {
    const inPeriod = (i: number) => i >= low && i <= high;
    const bars = (values: number[], sign: number) =>
      values.map((v, i) => ({ value: sign * v, itemStyle: { opacity: inPeriod(i) ? 1 : 0.35 } }));
    return {
      grid: { top: 30, left: 8, right: 16, bottom: 4, containLabel: true },
      legend: {
        data: ["nové v registru", "zaniklé"],
        selectedMode: false,
        top: 0,
        left: 0,
        itemWidth: 12,
        itemHeight: 12,
        textStyle: { color: TEXT.primary, fontSize: 12 },
      },
      tooltip: {
        trigger: "axis",
        axisPointer: { type: "shadow" },
        confine: true,
        textStyle: { color: TEXT.primary, fontSize: 12 },
        borderColor: TEXT.grid,
        formatter: (params: unknown) => {
          const i = (params as { dataIndex: number }[])[0].dataIndex;
          return [
            `<b>${labels[i]}</b>`,
            `nové v registru: <b>${number(data.new[i])}</b>`,
            `zaniklé: <b>${number(data.removed[i])}</b>`,
            `změněné údaje: ${number(data.changed[i])}`,
          ].join("<br>");
        },
      },
      xAxis: [
        {
        type: "category",
        data: labels,
        axisLabel: {
          color: TEXT.secondary,
          fontSize: 11,
          interval: (i: number) => months[i] % 12 === 0,
          formatter: (label: string) => label.slice(3),
        },
        axisTick: { show: false },
        axisLine: { lineStyle: { color: TEXT.grid } },
        },
        // the edges between months: without a gap at the ends, its point i is where month i begins,
        // so the highlight covers whole bars (on the axis of the bars it would go from middle to middle)
        { type: "category", data: months.concat(months.length).map(String), boundaryGap: false, show: false },
      ],
      yAxis: {
        type: "value",
        axisLabel: { color: TEXT.secondary, fontSize: 11, formatter: (v: number) => number(Math.abs(v)) },
        splitLine: { lineStyle: { color: TEXT.grid } },
      },
      series: [
        {
          name: "nové v registru",
          type: "bar",
          stack: "changes",
          barCategoryGap: "15%",
          color: CHANGE_COLORS.new,
          emphasis: { disabled: true },
          data: bars(data.new, 1),
        },
        {
          name: "zaniklé",
          type: "bar",
          stack: "changes",
          color: CHANGE_COLORS.removed,
          emphasis: { disabled: true },
          data: bars(data.removed, -1),
        },
        {
          name: "zvolené období",
          type: "line",
          xAxisIndex: 1,
          data: [],
          silent: true,
          markArea: {
            silent: true,
            itemStyle: { color: "rgba(96, 165, 250, 0.22)" },
            data: [[{ xAxis: low }, { xAxis: high + 1 }]],
          },
        },
      ],
    };
  }, [data, low, high, range]);

  return <Chart option={option} height={150} />;
}
