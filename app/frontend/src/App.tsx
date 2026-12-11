import { useEffect, useMemo, useState } from "react";
import BuildingDetail from "./BuildingDetail";
import BuildingsMap from "./BuildingsMap";
import { classesKey, type Attribute, type Classes, type Coloring } from "./coloring";
import { encodeFilters, isActive, type Filter, type FilterState } from "./filters";
import MapLegend from "./MapLegend";
import type { Styling } from "./mapStyle";
import SidePanel, { type Counts, type View } from "./SidePanel";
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
  const [filters, setFilters] = useState<Filter[]>([]);
  const [hiddenStates, setHiddenStates] = useState<FilterState[]>([]);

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

  const numeric = useMemo(() => {
    const names = new Set(attributes.loaded?.data.filter((a) => a.numeric).map((a) => a.name));
    return (name: string) => names.has(name);
  }, [attributes.loaded]);
  const styling = useMemo<Styling>(() => ({ coloring, filters, numeric, hiddenStates }), [coloring, filters, numeric, hiddenStates]);
  const filtered = filters.some(isActive);

  const query = new URLSearchParams({ month: String(month) });
  if (view) for (const [side, degrees] of Object.entries(view)) query.set(side, String(degrees));
  if (attribute) query.set("attribute", attribute);
  const encoded = encodeFilters(filters, numeric);
  if (encoded) query.set("filters", encoded);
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
          styling={styling}
          selectedCode={buildingCode}
          onView={setView}
          onSelect={setBuildingCode}
        >
          {(coloring || filtered) && (
            <MapLegend
              title={attributes.loaded?.data.find((a) => a.name === attribute)?.label ?? null}
              coloring={coloring}
              classCounts={classCounts}
              filtered={filtered}
              states={counts.loaded?.data.states ?? null}
              hiddenStates={hiddenStates}
              onToggleClass={(label) => setHidden((labels) => toggle(labels, label))}
              onToggleState={(state) => setHiddenStates((states) => toggle(states, state))}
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
          <SidePanel
            month={month}
            range={range}
            attributes={attributes.loaded?.data ?? null}
            counts={counts.loaded?.data ?? null}
            classCounts={classCounts}
            attribute={attribute}
            coloring={coloring}
            filters={filters}
            failed={attributes.failed || counts.failed || classes.failed}
            onFilters={setFilters}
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

function toggle<T>(list: T[], item: T): T[] {
  return list.includes(item) ? list.filter((i) => i !== item) : [...list, item];
}
