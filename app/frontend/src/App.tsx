import { useEffect, useMemo, useState } from "react";
import BuildingDetail from "./BuildingDetail";
import BuildingsMap from "./BuildingsMap";
import ColoringPanel, { type Counts, type View } from "./ColoringPanel";
import { classesKey, type Attribute, type Classes, type Coloring } from "./coloring";
import MapLegend from "./MapLegend";
import TimeSlider from "./TimeSlider";
import { buildTimeline, positionOf, type DatasetRange, type Month } from "./timeline";
import { useJson } from "./useJson";

export default function App() {
  const [range, setRange] = useState<DatasetRange | null>(null);
  // the thumb moves through many months while dragging; the map only gets the one it is released on
  const [dragged, setDragged] = useState<number | null>(null);
  const [selected, setSelected] = useState<number | null>(null);
  const [buildingCode, setBuildingCode] = useState<number | null>(null);
  const [view, setView] = useState<View | null>(null);
  const [attribute, setAttribute] = useState<string | null>(null);
  const [hidden, setHidden] = useState<string[]>([]);

  useEffect(() => {
    fetch("/api/dataset")
      .then((response) => response.json() as Promise<DatasetRange>)
      .then(setRange);
  }, []);

  const timeline = useMemo(() => (range ? buildTimeline(range) : []), [range]);
  const last = timeline.length - 1;
  const month = timeline[selected ?? last];

  const attributes = useJson<Attribute[]>("/api/attributes");
  const classes = useJson<Classes>(attribute && `/api/map/classes?attribute=${attribute}`);
  const coloring = useMemo<Coloring | null>(() => {
    if (!attribute || !classes.loaded) return null;
    // classes of the previous attribute stay loaded until the new ones arrive
    if (classesKey(classes.loaded.url) !== attribute) return null;
    return { ...classes.loaded.data, attribute, hidden, key: classesKey(classes.loaded.url) };
  }, [attribute, classes.loaded, hidden]);

  const query = new URLSearchParams({ month: String(month) });
  if (view) for (const [side, degrees] of Object.entries(view)) query.set(side, String(degrees));
  if (attribute) query.set("attribute", attribute);
  const counts = useJson<Counts>(view && month !== undefined ? `/api/map/counts?${query}` : null);
  // the counts and the classes load separately, so for a moment they can belong to different classes
  const classCounts = coloring && counts.loaded && classesKey(counts.loaded.url) === coloring.key ? counts.loaded.data.classes : null;

  if (!range) return <p>Načítání…</p>;

  const select = (position: number) => {
    setDragged(position);
    setSelected(position);
  };
  const goToMonth = (m: Month) => select(positionOf(m, range));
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
        >
          {coloring && (
            <MapLegend
              title={attributes.loaded?.data.find((a) => a.name === attribute)?.label ?? "Legenda"}
              coloring={coloring}
              classCounts={classCounts}
              onToggleClass={(label) =>
                setHidden((labels) => (labels.includes(label) ? labels.filter((l) => l !== label) : [...labels, label]))
              }
            />
          )}
        </BuildingsMap>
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
            attributes={attributes.loaded?.data ?? null}
            counts={counts.loaded?.data ?? null}
            classCounts={classCounts}
            attribute={attribute}
            coloring={coloring}
            failed={attributes.failed || counts.failed || classes.failed}
            onAttribute={(name) => {
              setAttribute(name);
              setHidden([]);
            }}
          />
        )}
      </div>
      <TimeSlider timeline={timeline} range={range} position={dragged ?? last} onDrag={setDragged} onSelect={select} />
    </div>
  );
}
