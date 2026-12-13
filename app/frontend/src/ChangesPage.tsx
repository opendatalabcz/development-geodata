import { useEffect, useMemo, useState } from "react";
import BuildingDetail from "./BuildingDetail";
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
}

export default function ChangesPage({ range, area, areaLoading, period, onPeriod }: Props) {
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

  const [hidden, setHidden] = useState<ChangeClass[]>([]);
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
        <h2>Změny</h2>
        <span className="area-line">
          <strong>{area ? areaName(area) : "Všechny obce v datech"}</strong>
          {area && <span className="muted"> · {area.kind === "municipality" ? "obec" : "část obce"}</span>}
        </span>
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
              counts={current?.counts ?? null}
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
              je {formatMonth(first, range)}. Vysoké sloupce bývají hromadné aktualizace registru, ne skutečná výstavba
              nebo demolice.
              {inBrno && " Brno nemá snímek z 05/2016, jeho květnové změny jsou až v 06/2016."}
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
              <Totals list={current} />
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
  counts: ChangeList["counts"] | null;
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
      <p className="muted">Klik na řádek skryje nebo ukáže budovy. Budova se ukazuje v podobě na konci období.</p>
    </div>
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
            <button onClick={() => onItem(item)}>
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

  return <Chart option={option} height={150} />;
}
