import { useCallback, useEffect, useMemo, useState } from "react";
import BuildingDetail from "./BuildingDetail";
import BuildingsMap from "./BuildingsMap";
import ColoringPanel, { type View } from "./ColoringPanel";
import { classesKey, type Classes, type Coloring, type Method } from "./coloring";
import { buildTimeline, formatMonth, type DatasetRange, type Month } from "./timeline";
import { useJson } from "./useJson";

export default function App() {
  const [range, setRange] = useState<DatasetRange | null>(null);
  // the thumb moves through many months while dragging; the map only gets the one it is released on
  const [dragged, setDragged] = useState<number | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [buildingCode, setBuildingCode] = useState<number | null>(null);
  const [view, setView] = useState<View | null>(null);
  const [attribute, setAttribute] = useState<string | null>(null);
  const [method, setMethod] = useState<Method>("fixed");
  const [hidden, setHidden] = useState<string[]>([]);

  // React's onChange fires on every move; the browser's own "change" event fires on release
  const sliderRef = useCallback((slider: HTMLInputElement | null) => {
    if (!slider) return;
    const select = () => setSelected(Number(slider.value));
    slider.addEventListener("change", select);
    return () => slider.removeEventListener("change", select);
  }, []);

  useEffect(() => {
    fetch("/api/dataset")
      .then((response) => response.json() as Promise<DatasetRange>)
      .then(setRange);
  }, []);

  const timeline = useMemo(() => (range ? buildTimeline(range) : []), [range]);
  const last = timeline.length - 1;
  const month = timeline[selected ?? last];

  const classes = useJson<Classes>(
    attribute && month !== undefined ? `/api/map/classes?attribute=${attribute}&method=${method}&month=${month}` : null,
  );
  const coloring = useMemo<Coloring | null>(() => {
    if (!attribute || !classes.loaded) return null;
    // classes of the previous attribute stay loaded until the new ones arrive
    if (new URLSearchParams(classes.loaded.url.split("?")[1]).get("attribute") !== attribute) return null;
    return { ...classes.loaded.data, attribute, hidden, key: classesKey(classes.loaded.url) };
  }, [attribute, classes.loaded, hidden]);

  if (!range) return <p>Načítání…</p>;

  const thumb = dragged ?? last;
  const goToMonth = (m: Month) => {
    const position = timeline.indexOf(m);
    if (position < 0) return;
    setDragged(position);
    setSelected(position);
  };
  return (
    <div className="app">
      <div className="content">
        <BuildingsMap
          month={month}
          dataYear={Math.floor(range.last_snapshot_month / 12)}
          coloring={coloring}
          selectedCode={buildingCode}
          onView={setView}
          onSelect={setBuildingCode}
        />
        {buildingCode !== null ? (
          <BuildingDetail
            key={buildingCode}
            code={buildingCode}
            month={month}
            range={range}
            onGoToMonth={goToMonth}
            onClose={() => setBuildingCode(null)}
          />
        ) : (
          <ColoringPanel
            month={month}
            range={range}
            view={view}
            attribute={attribute}
            method={method}
            coloring={coloring}
            classesFailed={classes.failed}
            onAttribute={(name) => {
              setAttribute(name);
              setHidden([]);
            }}
            onMethod={(chosen) => {
              setMethod(chosen);
              setHidden([]);
            }}
            onToggleClass={(label) =>
              setHidden((labels) => (labels.includes(label) ? labels.filter((l) => l !== label) : [...labels, label]))
            }
          />
        )}
      </div>
      <div className="timebar">
        <span className="label">{formatMonth(timeline[thumb], range)}</span>
        <input
          ref={sliderRef}
          type="range"
          min={0}
          max={timeline.length - 1}
          value={thumb}
          onChange={(event) => setDragged(Number(event.target.value))}
        />
      </div>
    </div>
  );
}
