import { useCallback, useMemo, useRef, useState } from "react";
import type { ECharts } from "echarts/core";
import Chart, { SERIES_COLORS, TEXT, type ChartOption } from "./Chart";
import { areaName, type Area } from "./SearchBox";
import { formatMonth, type DatasetRange, type Month } from "./timeline";
import { useJson } from "./useJson";

/** Months `start` to `end`, both included. */
export interface Period {
  start: Month;
  end: Month;
}

/** Colours of the kinds of change, the same in every view of the page. */
export const CHANGE_COLORS = { new: SERIES_COLORS[0], removed: SERIES_COLORS[1], changed: SERIES_COLORS[2] };

interface Timeline {
  first_month: Month;
  new: number[];
  removed: number[];
  changed: number[];
}

type Kind = "new" | "removed" | "usage" | "floors";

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
  counts: { new: number; removed: number; changed: number; usage: number; floors: number };
  listed: number;
  offset: number;
  items: ChangeItem[];
}

const number = (n: number) => n.toLocaleString("cs");
const toInput = (m: Month) => `${Math.floor(m / 12)}-${String((m % 12) + 1).padStart(2, "0")}`;
function fromInput(value: string): Month | null {
  const match = value.match(/^(\d{4})-(\d{2})$/);
  return match ? Number(match[1]) * 12 + Number(match[2]) - 1 : null;
}

/** Czech plural: one, two to four, five and more. */
function plural(n: number, one: string, few: string, many: string): string {
  return n === 1 ? one : n >= 2 && n <= 4 ? few : many;
}

/** The first month with changes: the first snapshot has nothing to compare with. */
export const firstChangeMonth = (range: DatasetRange) => range.first_snapshot_month + 1;

/** The last 12 months of the data. */
export function defaultPeriod(range: DatasetRange): Period {
  return { start: Math.max(range.last_snapshot_month - 11, firstChangeMonth(range)), end: range.last_snapshot_month };
}

interface Props {
  range: DatasetRange;
  area: Area | null;
  areaLoading: boolean;
  period: Period;
  onPeriod: (period: Period) => void;
  onItem: (item: ChangeItem) => void;
}

export default function ChangesPage({ range, area, areaLoading, period, onPeriod, onItem }: Props) {
  const areaQuery = area ? `area=${area.kind}:${area.code}` : "";
  const timeline = useJson<Timeline>(areaLoading ? null : `/api/changes/timeline?${areaQuery}`);
  const query = new URLSearchParams({ start: String(period.start), end: String(period.end) });
  if (area) query.set("area", `${area.kind}:${area.code}`);
  const list = useJson<ChangeList>(areaLoading ? null : `/api/changes/list?${query}`);
  const current = list.loaded?.url.endsWith(`?${query}`) ? list.loaded.data : null;
  const timelineCurrent = timeline.loaded?.url.endsWith(`?${areaQuery}`) ? timeline.loaded.data : null;
  const first = firstChangeMonth(range);
  const last = range.last_snapshot_month;
  const inBrno = !area || area.name === "Brno" || area.municipality === "Brno";

  return (
    <main className="page changes">
      <h2>Změny</h2>
      <p className="area-line">
        <strong>{area ? areaName(area) : "Všechny obce v datech"}</strong>
        {area && <span className="muted"> · {area.kind === "municipality" ? "obec" : "část obce"}</span>}
      </p>
      <p className="muted">
        Co se v registru změnilo mezi dvěma daty: nové a zaniklé stavby a změny využití nebo počtu podlaží. Oblast
        změníte vyhledáním v horní liště.
      </p>

      <div className="period" role="group" aria-label="Období">
        <label>
          Od{" "}
          <input
            type="month"
            min={toInput(first)}
            max={toInput(period.end)}
            value={toInput(period.start)}
            onChange={(event) => {
              const m = fromInput(event.target.value);
              if (m !== null && m >= first && m <= period.end) onPeriod({ ...period, start: m });
            }}
          />
        </label>
        <label>
          do{" "}
          <input
            type="month"
            min={toInput(period.start)}
            max={toInput(last)}
            value={toInput(period.end)}
            onChange={(event) => {
              const m = fromInput(event.target.value);
              if (m !== null && m >= period.start && m <= last) onPeriod({ ...period, end: m });
            }}
          />
        </label>
        <span className="presets">
          <button onClick={() => onPeriod(defaultPeriod(range))}>posledních 12 měsíců</button>
          <button onClick={() => onPeriod({ start: first, end: last })}>celé období</button>
        </span>
      </div>

      <section>
        <h3>Nové a zaniklé stavby po měsících</h3>
        {timeline.failed && <p className="error">Časovou osu se nepodařilo načíst.</p>}
        {timelineCurrent ? (
          <ChangesTimeline data={timelineCurrent} range={range} period={period} onPeriod={onPeriod} />
        ) : (
          !timeline.failed && <p className="muted">Načítání…</p>
        )}
        <p className="chart-note muted">
          Tažením v grafu vyberete období. Změny se počítají mezi měsíčními snímky registru od{" "}
          {formatMonth(range.first_snapshot_month, range)}, takže první měsíc se změnami je {formatMonth(first, range)}.
          Vysoké sloupce bývají hromadné aktualizace registru, ne skutečná výstavba nebo demolice.
          {inBrno && " Brno nemá snímek z 05/2016, jeho květnové změny jsou až v 06/2016."}
        </p>
      </section>

      <section>
        <h3>
          Seznam změn{" "}
          <span className="muted period-label">
            {formatMonth(period.start, range)} – {formatMonth(period.end, range)}
          </span>
        </h3>
        {list.failed && <p className="error">Seznam změn se nepodařilo načíst.</p>}
        {current ? (
          <>
            <Totals list={current} />
            <ChangeRows key={list.loaded!.url} first={current} url={list.loaded!.url} range={range} onItem={onItem} />
          </>
        ) : (
          !list.failed && <p className="muted">Načítání…</p>
        )}
      </section>
    </main>
  );
}

function Totals({ list }: { list: ChangeList }) {
  const { counts } = list;
  return (
    <>
      <p className="totals">
        <Swatch color={CHANGE_COLORS.new} /> {number(counts.new)} {plural(counts.new, "nová", "nové", "nových")} ·{" "}
        <Swatch color={CHANGE_COLORS.removed} /> {number(counts.removed)}{" "}
        {plural(counts.removed, "zaniklá", "zaniklé", "zaniklých")} · <Swatch color={CHANGE_COLORS.changed} />{" "}
        {number(counts.usage)} {plural(counts.usage, "změna", "změny", "změn")} využití · {number(counts.floors)}{" "}
        {plural(counts.floors, "změna", "změny", "změn")} podlaží
      </p>
      <p className="muted chart-note">
        Údaje se změnily u {number(counts.changed)} {plural(counts.changed, "budovy", "budov", "budov")}. V seznamu
        jsou jen změny využití a podlaží z jedné hodnoty na jinou; doplnění chybějící hodnoty a změny ostatních údajů
        ukazuje detail budovy.
      </p>
    </>
  );
}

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

  if (items.length === 0) return <p className="empty">V tomto období se v oblasti nic nezměnilo.</p>;
  return (
    <>
      <ul className="change-list">
        {items.map((item) => (
          <li key={`${item.kind}-${item.code}-${item.month}`}>
            <button onClick={() => onItem(item)} disabled={!item.center} title={item.center ? "Ukázat na mapě" : "Budova nemá polohu"}>
              <Swatch color={CHANGE_COLORS[item.kind === "new" || item.kind === "removed" ? item.kind : "changed"]} />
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
  switch (item.kind) {
    case "new":
      return `Nová – ${usage}`;
    case "removed":
      return `Zaniklá – ${usage}`;
    case "usage":
      return `Využití: ${item.before} → ${item.after}`;
    case "floors":
      return `Podlaží: ${item.before} → ${item.after}`;
  }
}

/** Monthly bars of new buildings above the axis and removed ones below it; dragging over the chart
 * chooses the period. */
function ChangesTimeline({
  data,
  range,
  period,
  onPeriod,
}: {
  data: Timeline;
  range: DatasetRange;
  period: Period;
  onPeriod: (period: Period) => void;
}) {
  const [drag, setDrag] = useState<[number, number] | null>(null);
  const months = data.new.map((_, i) => data.first_month + i);
  const labels = months.map((m) => formatMonth(m, range));
  const [low, high] = drag
    ? [Math.min(...drag), Math.max(...drag)]
    : [period.start - data.first_month, period.end - data.first_month];

  // the chart's mouse handlers are set once, so they read the latest values from refs
  const latest = useRef({ onPeriod, first: data.first_month, count: months.length });
  latest.current = { onPeriod, first: data.first_month, count: months.length };

  const onInit = useCallback((chart: ECharts) => {
    const zr = chart.getZr();
    const indexAt = (x: number, y: number) => {
      // in the grid's coordinates x is the index of the month
      const [i] = chart.convertFromPixel({ gridIndex: 0 }, [x, y]) as number[];
      return Math.min(Math.max(Math.round(i) || 0, 0), latest.current.count - 1);
    };
    let anchor: number | null = null;
    let current = 0;
    zr.on("mousedown", (event) => {
      if (!chart.containPixel("grid", [event.offsetX, event.offsetY])) return;
      anchor = current = indexAt(event.offsetX, event.offsetY);
      setDrag([anchor, current]);
    });
    zr.on("mousemove", (event) => {
      if (anchor === null) return;
      current = indexAt(event.offsetX, event.offsetY);
      setDrag([anchor, current]);
    });
    const finish = () => {
      if (anchor === null) return;
      const { first, onPeriod } = latest.current;
      onPeriod({ start: first + Math.min(anchor, current), end: first + Math.max(anchor, current) });
      anchor = null;
      setDrag(null);
    };
    zr.on("mouseup", finish);
    zr.on("globalout", finish);
  }, []);

  const option = useMemo<ChartOption>(() => {
    const inPeriod = (i: number) => i >= low && i <= high;
    const bars = (values: number[], sign: number) =>
      values.map((v, i) => ({ value: sign * v, itemStyle: { opacity: inPeriod(i) ? 1 : 0.35 } }));
    return {
      grid: { top: 30, left: 8, right: 16, bottom: 4, containLabel: true },
      legend: {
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
      xAxis: {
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
          markArea: {
            silent: true,
            itemStyle: { color: "rgba(37, 125, 224, 0.08)" },
            data: [[{ xAxis: labels[low] }, { xAxis: labels[high] }]],
          },
        },
        {
          name: "zaniklé",
          type: "bar",
          stack: "changes",
          color: CHANGE_COLORS.removed,
          emphasis: { disabled: true },
          data: bars(data.removed, -1),
        },
      ],
    };
  }, [data, low, high, range]);

  return (
    <div className="changes-timeline">
      <Chart option={option} height={220} onInit={onInit} />
      <TimelineTable data={data} />
    </div>
  );
}

function TimelineTable({ data }: { data: Timeline }) {
  const years = new Map<number, [number, number, number]>();
  data.new.forEach((_, i) => {
    const year = Math.floor((data.first_month + i) / 12);
    const row = years.get(year) ?? [0, 0, 0];
    row[0] += data.new[i];
    row[1] += data.removed[i];
    row[2] += data.changed[i];
    years.set(year, row);
  });
  return (
    <details className="chart-table">
      <summary>Tabulka po letech</summary>
      <table>
        <thead>
          <tr>
            <th>Rok</th>
            <th>Nové v registru</th>
            <th>Zaniklé</th>
            <th>Změněné údaje</th>
          </tr>
        </thead>
        <tbody>
          {[...years].map(([year, [n, r, c]]) => (
            <tr key={year}>
              <th scope="row">{year}</th>
              <td>{number(n)}</td>
              <td>{number(r)}</td>
              <td>{number(c)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}
