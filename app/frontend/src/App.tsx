import { useEffect, useMemo, useState } from "react";
import BuildingDetail from "./BuildingDetail";
import BuildingsMap, { type Focus } from "./BuildingsMap";
import { classesKey, type Attribute, type Classes, type Coloring } from "./coloring";
import { encodeFilters, isActive, type Filter, type FilterState } from "./filters";
import MapLegend from "./MapLegend";
import type { Styling } from "./mapStyle";
import SidePanel, { type Counts, type View } from "./SidePanel";
import SearchBox, { areaName, type Area } from "./SearchBox";
import TimeSlider from "./TimeSlider";
import { buildTimeline, positionOf, type DatasetRange, type Month } from "./timeline";
import { useJson } from "./useJson";
import AboutPage from "./AboutPage";
import AnalysisPage from "./AnalysisPage";
import ChangesPage, { defaultPeriod, type ChangeItem, type Period } from "./ChangesPage";
import { PAGES, sameArea, useAddress } from "./pages";

const CUZK_CONDITIONS =
  "https://cuzk.gov.cz/Predpisy/Podminky-poskytovani-prostor-dat-a-sitovych-sluzeb/Podminky-poskytovani-prostorovych-dat-CUZK.aspx";

export default function App() {
  const { page, area: areaRef, navigate } = useAddress();
  const goTo = (target: typeof page) => navigate({ page: target });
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
  const [area, setArea] = useState<Area | null>(null);
  const [focus, setFocus] = useState<Focus | null>(null);
  const [showRemoved, setShowRemoved] = useState(false);
  const [showUnknownStart, setShowUnknownStart] = useState(true);
  const [period, setPeriod] = useState<Period | null>(null);

  // the area in the address; one chosen in the search is already known, one from a link or a
  // back button is looked up (and taken out of the address when it does not exist)
  useEffect(() => {
    if (!areaRef) {
      setArea(null);
      return;
    }
    if (area && sameArea(area, areaRef)) return;
    const request = new AbortController();
    fetch(`/api/areas/${areaRef.kind}/${areaRef.code}`, { signal: request.signal })
      .then((response) => {
        if (response.status === 404) navigate({ area: null }, true);
        return response.ok ? (response.json() as Promise<Area>) : null;
      })
      .then((found) => {
        if (!found) return;
        setArea(found);
        setFocus({ bbox: found.bbox });
      })
      .catch(() => {});
    return () => request.abort();
  }, [areaRef?.kind, areaRef?.code]);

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
  const filtered = filters.some(isActive);
  const styling = useMemo<Styling>(
    () => ({ coloring, filters, numeric, hiddenStates, showRemoved, showUnknownStart }),
    [coloring, filters, numeric, hiddenStates, showRemoved, showUnknownStart],
  );

  const query = new URLSearchParams({ month: String(month) });
  if (view) for (const [side, degrees] of Object.entries(view)) query.set(side, String(degrees));
  if (attribute) query.set("attribute", attribute);
  const encoded = encodeFilters(filters, numeric);
  if (encoded) query.set("filters", encoded);
  const areaParam = area ? `${area.kind}:${area.code}` : null;
  if (areaParam) query.set("area", areaParam);
  const counts = useJson<Counts>(view && month !== undefined ? `/api/map/counts?${query}` : null);
  // the counts and the classes load separately, so for a moment they can belong to different classes
  const classCounts = coloring && counts.loaded && classesKey(counts.loaded.url) === coloring.key ? counts.loaded.data.classes : null;

  if (!range) return <p>Načítání…</p>;

  const select = (position: number) => {
    setDragged(position);
    setSelected(position);
  };
  const goToMonth = (m: Month) => select(positionOf(m, range));
  const showBuilding = (code: number, center: [number, number] | null) => {
    setBuildingCode(code);
    if (center) setFocus({ center });
    goTo("map");
  };
  const showChange = (item: ChangeItem) => {
    // a removed building is shown in its last month
    goToMonth(item.kind === "removed" ? item.month - 1 : item.month);
    showBuilding(item.code, item.center);
  };
  return (
    <div className="app">
      <header className="topbar">
        <h1>Vývoj zástavby</h1>
        <nav className="tabs" aria-label="Části aplikace">
          {PAGES.map((p) => (
            <a
              key={p.id}
              // with the area, so a tab opened in a new window keeps it
              href={p.path + window.location.search}
              aria-current={p.id === page ? "page" : undefined}
              onClick={(event) => {
                event.preventDefault();
                goTo(p.id);
              }}
            >
              {p.label}
            </a>
          ))}
        </nav>
        <SearchBox
          area={area}
          onArea={(chosen) => {
            setArea(chosen);
            if (chosen) setFocus({ bbox: chosen.bbox });
            navigate({
              area: chosen && { kind: chosen.kind, code: chosen.code },
              // the analysis and changes pages show the chosen area themselves
              ...(chosen && page !== "analysis" && page !== "changes" ? { page: "map" as const } : {}),
            });
          }}
          onBuilding={(building) => showBuilding(building.code, building.center)}
        />
      </header>
      {page === "analysis" && month !== undefined && <AnalysisPage month={month} range={range} area={area} areaLoading={areaRef !== null && area === null} />}
      {page === "changes" && (
        <ChangesPage
          range={range}
          area={area}
          areaLoading={areaRef !== null && area === null}
          period={period ?? defaultPeriod(range)}
          onPeriod={setPeriod}
          onItem={showChange}
        />
      )}
      {page === "about" && <AboutPage range={range} />}
      {/* the map stays mounted on other pages, so it keeps its view, date, colouring and filters */}
      <div className="content" hidden={page !== "map"}>
        <BuildingsMap
          month={month}
          styling={styling}
          selectedCode={buildingCode}
          focus={focus}
          onView={setView}
          onSelect={setBuildingCode}
        >
          {(coloring || filtered) && (
            <MapLegend
              title={attributes.loaded?.data.find((a) => a.name === attribute)?.label ?? null}
              coloring={coloring}
              classCounts={classCounts}
              filtered={filtered}
              totalLabel={area ? (area.kind === "municipality" ? "obec" : "část obce") : "celkem"}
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
            area={area}
            failed={attributes.failed || counts.failed || classes.failed}
            showRemoved={showRemoved}
            showUnknownStart={showUnknownStart}
            onShowUnknownStart={setShowUnknownStart}
            onShowRemoved={setShowRemoved}
            onFilters={setFilters}
            onAttribute={(name) => {
              setAttribute(name);
              setHidden([]);
            }}
          />
        )}
      </div>
      <TimeSlider
        hidden={page !== "map" && !(page === "analysis" && area)}
        timeline={timeline}
        range={range}
        position={dragged ?? last}
        onDrag={setDragged}
        onSelect={select}
      />
      <footer className="footer">
        {/* CC BY 4.0 of ČÚZK asks for the source with the year the data is current to, the conditions and a note of changes */}
        Data: RÚIAN, ©{" "}
        <a href={CUZK_CONDITIONS} target="_blank" rel="noopener">
          ČÚZK, {Math.floor(range.last_snapshot_month / 12)}
        </a>
        ,{" "}
        <a href="https://creativecommons.org/licenses/by/4.0/deed.cs" target="_blank" rel="noopener">
          CC BY 4.0
        </a>{" "}
        (upraveno) · podkladová mapa:{" "}
        <a href="https://openfreemap.org" target="_blank" rel="noopener">
          OpenFreeMap
        </a>
        , ©{" "}
        <a href="https://www.openmaptiles.org/" target="_blank" rel="noopener">
          OpenMapTiles
        </a>
        , data ©{" "}
        <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener">
          OpenStreetMap
        </a>
      </footer>
    </div>
  );
}

function toggle<T>(list: T[], item: T): T[] {
  return list.includes(item) ? list.filter((i) => i !== item) : [...list, item];
}
