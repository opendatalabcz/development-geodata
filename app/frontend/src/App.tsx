import { useEffect, useMemo, useState } from "react";
import BuildingsMap from "./BuildingsMap";
import { buildTimeline, formatMonth, type DatasetRange } from "./timeline";

export default function App() {
  const [range, setRange] = useState<DatasetRange | null>(null);
  const [index, setIndex] = useState<number | null>(null);

  useEffect(() => {
    fetch("/api/dataset")
      .then((response) => response.json() as Promise<DatasetRange>)
      .then(setRange);
  }, []);

  const timeline = useMemo(() => (range ? buildTimeline(range) : []), [range]);
  if (!range) return <p>Načítání…</p>;

  const current = index ?? timeline.length - 1;
  return (
    <div className="app">
      <BuildingsMap month={timeline[current]} dataYear={Math.floor(range.last_snapshot_month / 12)} />
      <div className="timebar">
        <span className="label">{formatMonth(timeline[current], range)}</span>
        <input
          type="range"
          min={0}
          max={timeline.length - 1}
          value={current}
          onChange={(event) => setIndex(Number(event.target.value))}
        />
      </div>
    </div>
  );
}
