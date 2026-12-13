import { useEffect, useRef } from "react";
import { BarChart, LineChart } from "echarts/charts";
import { GridComponent, LegendComponent, MarkAreaComponent, TooltipComponent } from "echarts/components";
import { init, use, type ComposeOption, type ECharts } from "echarts/core";
import type { BarSeriesOption, LineSeriesOption } from "echarts/charts";
import type { GridComponentOption, LegendComponentOption, MarkAreaComponentOption, TooltipComponentOption } from "echarts/components";
import { SVGRenderer } from "echarts/renderers";

// only the parts the app uses, so the bundle stays small
use([BarChart, LineChart, GridComponent, LegendComponent, MarkAreaComponent, TooltipComponent, SVGRenderer]);

export type ChartOption = ComposeOption<
  | BarSeriesOption
  | LineSeriesOption
  | GridComponentOption
  | LegendComponentOption
  | MarkAreaComponentOption
  | TooltipComponentOption
>;

/** Categorical colours in a fixed order (validated for colour blindness as adjacent pairs);
 * "ostatní" and unknown values are grey. */
export const SERIES_COLORS = ["#257de0", "#f47230", "#00b894", "#f2a600", "#ee7fac"];
export const REST_COLOR = "#b8c0c8";
export const TEXT = { primary: "#1f2933", secondary: "#66727f", grid: "#e2e6ea" };

interface Props {
  option: ChartOption;
  height: number;
  /** Called once with the chart, e.g. to listen to the mouse; the chart is disposed on unmount. */
  onInit?: (chart: ECharts) => void;
}

/** An ECharts chart that follows the size of its box. */
export default function Chart({ option, height, onInit }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const chart = useRef<ECharts | null>(null);

  useEffect(() => {
    const instance = init(box.current!, null, { renderer: "svg", locale: "EN" });
    chart.current = instance;
    onInit?.(instance);
    const observer = new ResizeObserver(() => instance.resize());
    observer.observe(box.current!);
    return () => {
      observer.disconnect();
      instance.dispose();
      chart.current = null;
    };
  }, []);

  useEffect(() => {
    chart.current?.setOption(option, { notMerge: true });
  }, [option]);

  return <div ref={box} style={{ height, width: "100%", overflow: "hidden" }} />;
}
