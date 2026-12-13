import { useMemo } from "react";
import Chart, { REST_COLOR, SERIES_COLORS, TEXT, type ChartOption } from "./Chart";

export interface Construction {
  total: number;
  with_year: number;
  usage_groups: string[];
  material_groups: string[];
  /** Periods of completion as the registry has them, up to the chosen date. */
  periods: { label: string; usage: number[]; material: number[] }[];
  years: { year: number; count: number }[];
}

const number = (n: number) => n.toLocaleString("cs");
const sum = (values: number[]) => values.reduce((a, b) => a + b, 0);
const share = (part: number, whole: number) => (whole ? `${Math.round((100 * part) / whole)} %` : "–");

/** The last group ("ostatní", "nezjištěno") is grey, the others take the categorical colours in order. */
function colors(groups: string[], restLabels: string[]): string[] {
  let next = 0;
  return groups.map((g) => (restLabels.includes(g) ? REST_COLOR : SERIES_COLORS[next++]));
}

const axisLabel = { color: TEXT.secondary, fontSize: 11 };
const valueAxis = {
  type: "value" as const,
  axisLabel: { ...axisLabel, formatter: (v: number) => number(v) },
  splitLine: { lineStyle: { color: TEXT.grid } },
};
// the legend only names the classes: clicking it does not hide them
const legend = { selectedMode: false, top: 0, left: 0, itemWidth: 12, itemHeight: 12, textStyle: { color: TEXT.primary, fontSize: 12 } };
const tooltipBase = {
  confine: true,
  textStyle: { color: TEXT.primary, fontSize: 12 },
  borderColor: TEXT.grid,
};
// a thin surface-coloured edge separates stacked segments and neighbouring bars
const segmentGap = { borderColor: "#fff", borderWidth: 1 };

function marker(color: string) {
  return `<span style="display:inline-block;width:10px;height:10px;margin-right:6px;border-radius:2px;background:${color}"></span>`;
}

/** 100% stacked bars, one per period, with the number of buildings under each label. */
function shareOption(labels: string[], counts: number[][], groups: string[], groupColors: string[]): ChartOption {
  const totals = counts.map(sum);
  return {
    grid: { top: 36, left: 8, right: 8, bottom: 4, containLabel: true },
    legend: { ...legend, data: groups },
    tooltip: {
      ...tooltipBase,
      trigger: "axis",
      axisPointer: { type: "shadow" },
      formatter: (params: unknown) => {
        const items = params as { dataIndex: number; seriesIndex: number; seriesName: string; color: string }[];
        const column = items[0].dataIndex;
        const rows = [...items].reverse().map((i) => {
          const count = counts[column][i.seriesIndex];
          return `${marker(i.color)}${i.seriesName}: <b>${share(count, totals[column])}</b> (${number(count)})`;
        });
        return [`<b>${labels[column]}</b> · ${number(totals[column])} budov`, ...rows].join("<br>");
      },
    },
    xAxis: {
      type: "category",
      data: labels.map((label, i) => `${label}\nn = ${number(totals[i])}`),
      axisLabel: { ...axisLabel, interval: 0, lineHeight: 15 },
      axisTick: { show: false },
      axisLine: { lineStyle: { color: TEXT.grid } },
    },
    yAxis: { ...valueAxis, max: 100, axisLabel: { ...axisLabel, formatter: (v: number) => `${v} %` } },
    series: groups.map((name, i) => ({
      name,
      type: "bar",
      stack: "share",
      barMaxWidth: 56,
      color: groupColors[i],
      itemStyle: segmentGap,
      emphasis: { disabled: true },
      data: counts.map((c, j) => (totals[j] ? (100 * c[i]) / totals[j] : 0)),
    })),
  };
}

function shareRows(labels: string[], counts: number[][]): string[][] {
  return labels.map((label, i) => {
    const total = sum(counts[i]);
    return [label, ...counts[i].map((c) => `${share(c, total)} (${number(c)})`), number(total)];
  });
}

export default function ConstructionCharts({ data }: { data: Construction }) {
  const labels = data.periods.map((p) => p.label);
  const usage = data.periods.map((p) => p.usage);
  const material = data.periods.map((p) => p.material);
  const inUsage = sum(usage.map(sum));
  const inMaterial = sum(material.map(sum));
  const years = data.years.map((y) => String(y.year));
  const firstYear = data.years[0]?.year ?? 2001;
  const yearTotals = data.years.map((y) => y.count);
  const inYears = sum(yearTotals);

  const usageOption = useMemo(
    () => shareOption(labels, usage, data.usage_groups, colors(data.usage_groups, ["ostatní"])),
    [data],
  );
  const materialOption = useMemo(
    () => shareOption(labels, material, data.material_groups, colors(data.material_groups, ["nezjištěno"])),
    [data],
  );

  const paceOption = useMemo<ChartOption>(
    () => ({
      grid: { top: 12, left: 8, right: 16, bottom: 4, containLabel: true },
      tooltip: {
        ...tooltipBase,
        trigger: "axis",
        formatter: (params: unknown) => {
          const [item] = params as { axisValue: string; value: number }[];
          return `<b>${item.axisValue}</b><br>dokončeno: <b>${number(item.value)}</b>`;
        },
      },
      xAxis: { type: "category", data: years, boundaryGap: false, axisLabel, axisTick: { show: false }, axisLine: { lineStyle: { color: TEXT.grid } } },
      yAxis: valueAxis,
      series: [
        {
          type: "line",
          data: yearTotals,
          color: SERIES_COLORS[0],
          lineStyle: { width: 2 },
          symbol: "circle",
          symbolSize: 8,
          showSymbol: false,
          itemStyle: { borderColor: "#fff", borderWidth: 2 },
        },
      ],
    }),
    [data],
  );

  const noYears = data.years.length === 0;
  const yearNote = (
    <>
      Rok dokončení uvádí registr po jednotlivých letech až od {firstYear}; starší budovy mají jen období.
      {!noYears && ` Rok od ${firstYear} má ${number(inYears)} z ${number(data.total)} budov.`}
    </>
  );

  return (
    <>
      <figure className="chart wide" id="vystavba-vyuziti">
        <figcaption>Vývoj způsobů využití</figcaption>
        <p className="muted chart-note">
          Podíly v procentech podle období dokončení; vstupuje {number(inUsage)} z {number(data.total)} budov s
          vyplněným rokem dokončení. n = počet budov v období.
        </p>
        {inUsage === 0 ? (
          <p className="muted">Žádná budova nemá vyplněný rok dokončení.</p>
        ) : (
          <>
            <Chart option={usageOption} height={320} />
            <DataTable head={["Období", ...data.usage_groups, "n"]} rows={shareRows(labels, usage)} />
          </>
        )}
      </figure>

      <figure className="chart wide" id="vystavba-konstrukce">
        <figcaption>Druh konstrukce podle období dokončení</figcaption>
        <p className="muted chart-note">
          Podíly v procentech; vstupuje {number(inMaterial)} z {number(data.total)} budov s vyplněným rokem i druhem
          konstrukce. n = počet budov v období.
        </p>
        {inMaterial === 0 ? (
          <p className="muted">Žádná budova nemá vyplněný rok i druh konstrukce.</p>
        ) : (
          <>
            <Chart option={materialOption} height={320} />
            <DataTable head={["Období", ...data.material_groups, "n"]} rows={shareRows(labels, material)} />
          </>
        )}
      </figure>

      <figure className="chart wide" id="vystavba-tempo">
        <figcaption>Tempo výstavby podle roku dokončení</figcaption>
        <p className="muted chart-note">Počet dokončených budov za rok. {yearNote}</p>
        {noYears ? (
          <p className="muted">Před rokem {firstYear} nejsou jednotlivé roky dokončení známé.</p>
        ) : (
          <>
            <Chart option={paceOption} height={240} />
            <DataTable head={["Rok", "dokončeno"]} rows={data.years.map((y) => [String(y.year), number(y.count)])} />
          </>
        )}
      </figure>
    </>
  );
}

function DataTable({ head, rows }: { head: string[]; rows: string[][] }) {
  return (
    <details className="chart-table">
      <summary>Tabulka</summary>
      <table>
        <thead>
          <tr>
            {head.map((h) => (
              <th key={h} scope="col">
                {h}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row[0]}>
              {row.map((cell, i) => (i === 0 ? <th key={i} scope="row">{cell}</th> : <td key={i}>{cell}</td>))}
            </tr>
          ))}
        </tbody>
      </table>
    </details>
  );
}
