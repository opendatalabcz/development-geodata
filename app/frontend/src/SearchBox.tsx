import { useEffect, useState } from "react";
import { useJson } from "./useJson";

/** A municipality or its part; bbox is the extent of its buildings [west, south, east, north]. */
export interface Area {
  kind: "municipality" | "district";
  code: number;
  name: string;
  municipality: string | null;
  bbox: [number, number, number, number];
}

export interface BuildingHit {
  code: number;
  label: string;
  removed: boolean;
  /** Null for a building without a location. */
  center: [number, number] | null;
}

interface Results {
  areas: Area[];
  buildings: BuildingHit[];
}

/** "Královo Pole (Brno)", or the name of a municipality. */
export function areaName(area: Area): string {
  return area.municipality ? `${area.name} (${area.municipality})` : area.name;
}

// a request after every key would be wasted
const TYPING_PAUSE_MS = 250;

interface Props {
  area: Area | null;
  onArea: (area: Area | null) => void;
  onBuilding: (building: BuildingHit) => void;
}

export default function SearchBox({ area, onArea, onBuilding }: Props) {
  const [text, setText] = useState(area ? areaName(area) : "");
  const [query, setQuery] = useState("");
  const [open, setOpen] = useState(false);
  const [active, setActive] = useState(0);

  // the area can also change from outside: a link, the back button
  useEffect(() => setText(area ? areaName(area) : ""), [area]);

  useEffect(() => {
    const timer = setTimeout(() => setQuery(text.trim()), TYPING_PAUSE_MS);
    return () => clearTimeout(timer);
  }, [text]);

  const results = useJson<Results>(query ? `/api/search?q=${encodeURIComponent(query)}` : null);
  const current = results.loaded && results.loaded.url.endsWith(encodeURIComponent(query)) ? results.loaded.data : null;
  const items = current ? [...current.areas.map((a) => ({ area: a })), ...current.buildings.map((b) => ({ building: b }))] : [];

  const choose = (item: (typeof items)[number]) => {
    if ("area" in item) {
      setText(areaName(item.area));
      onArea(item.area);
    } else {
      // the building is named by its detail; the field keeps showing the chosen area
      setText(area ? areaName(area) : "");
      onBuilding(item.building);
    }
    setOpen(false);
  };
  const clear = () => {
    setText("");
    onArea(null);
  };

  return (
    <div className="search" role="search">
      <input
        type="search"
        value={text}
        placeholder="Hledat obec, část obce, číslo domu, kód…"
        aria-label="Hledat"
        aria-expanded={open && query !== ""}
        aria-controls="search-results"
        onChange={(event) => {
          setText(event.target.value);
          setActive(0);
          setOpen(true);
        }}
        onFocus={() => setOpen(true)}
        onBlur={() => setOpen(false)}
        onKeyDown={(event) => {
          if (event.key === "Escape") setOpen(false);
          else if (event.key === "ArrowDown") setActive((i) => Math.min(i + 1, items.length - 1));
          else if (event.key === "ArrowUp") setActive((i) => Math.max(i - 1, 0));
          else if (event.key === "Enter" && items[active]) choose(items[active]);
          else return;
          event.preventDefault();
        }}
      />
      {text && (
        <button className="clear" aria-label={area ? "Zrušit vybranou oblast" : "Smazat hledání"} onClick={clear}>
          ✕
        </button>
      )}
      {open && query !== "" && (
        <ul id="search-results" className="results" role="listbox">
          {current && items.length === 0 && <li className="muted">Nic nenalezeno</li>}
          {!current && <li className="muted">{results.failed ? "Hledání se nepodařilo." : "Hledání…"}</li>}
          {items.map((item, i) => (
            <li
              key={"area" in item ? `${item.area.kind}${item.area.code}` : item.building.code}
              role="option"
              aria-selected={i === active}
              // mousedown, so the field does not lose focus and close the list first
              onMouseDown={(event) => {
                event.preventDefault();
                choose(item);
              }}
              onMouseEnter={() => setActive(i)}
            >
              {"area" in item ? (
                <>
                  <span>{item.area.name}</span>
                  <span className="kind">{item.area.municipality ? `část obce ${item.area.municipality}` : "obec"}</span>
                </>
              ) : (
                <>
                  <span>{item.building.label}</span>
                  <span className="kind">{item.building.removed ? "zaniklá budova" : "budova"}</span>
                </>
              )}
            </li>
          ))}
        </ul>
      )}
    </div>
  );
}
