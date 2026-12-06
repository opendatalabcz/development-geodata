import { useCallback, useEffect, useMemo, useState } from "react";
import BuildingsMap from "./BuildingsMap";
import { buildTimeline, formatMonth, type DatasetRange } from "./timeline";

export default function App() {
  const [range, setRange] = useState<DatasetRange | null>(null);
  // the thumb moves through many months while dragging; the map only gets the one it is released on
  const [dragged, setDragged] = useState<number | null>(null);
  const [selected, setSelected] = useState<number | null>(null);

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
  if (!range) return <p>Načítání…</p>;

  const last = timeline.length - 1;
  const thumb = dragged ?? last;
  return (
    <div className="app">
      <BuildingsMap month={timeline[selected ?? last]} dataYear={Math.floor(range.last_snapshot_month / 12)} />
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
