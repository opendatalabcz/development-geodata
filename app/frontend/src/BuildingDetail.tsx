import { useEffect, useState } from "react";
import { formatMonth, type DatasetRange, type Month } from "./timeline";

type Value = string | number | string[] | null;

interface Version {
  valid_from: string;
  valid_to: string | null;
  end_reason: "change" | "removed" | null;
  start_month: Month;
  end_month: Month | null;
  geom_kind: "polygon" | "point" | null;
  attributes: Record<string, Value>;
  changed: string[];
}

interface Building {
  code: number;
  municipality: string;
  versions: Version[];
}

const LABELS: Record<string, string> = {
  building_type_code: "Typ objektu",
  usage_type_code: "Způsob využití",
  construction_type_code: "Druh konstrukce",
  floor_count: "Počet podlaží",
  unit_count: "Počet bytů",
  built_up_area: "Zastavěná plocha",
  completion_date: "Datum dokončení",
  water_connection_code: "Vodovod",
  sewage_connection_code: "Kanalizace",
  gas_connection_code: "Plyn",
  elevator_code: "Výtah",
  heating_type_code: "Způsob vytápění",
  house_numbers: "Čísla domů",
  parcel_ids: "Parcely (ID)",
};

/** "2015-09-01" -> month number */
function monthOf(date: string): Month {
  const [year, month] = date.split("-").map(Number);
  return year * 12 + month - 1;
}

function formatValue(attribute: string, value: Value): string {
  if (value === null) return "nevyplněno";
  if (Array.isArray(value)) return value.join(", ");
  if (attribute === "built_up_area") return `${value.toLocaleString("cs")} m²`;
  if (attribute === "completion_date") return String(value).split("-").map(Number).reverse().join(". ");
  return String(value);
}

function title(building: Building): string {
  const { house_numbers, building_type_code } = building.versions[building.versions.length - 1].attributes;
  if (!Array.isArray(house_numbers)) return `Budova bez čísla, ${building.municipality}`;
  const prefix = String(building_type_code).includes("evidenčním") ? "č. ev." : "č. p.";
  return `Budova ${prefix} ${house_numbers.join(", ")}, ${building.municipality}`;
}

const GEOMETRY_NAMES = { polygon: "obrys", point: "jen bod" };

function GeometryChange({ from, to }: { from: Version["geom_kind"]; to: Version["geom_kind"] }) {
  if (from === to) return to === "point" ? "Poloha bodu" : "Tvar nebo poloha obrysu";
  const name = (kind: Version["geom_kind"]) => (kind ? GEOMETRY_NAMES[kind] : "nevyplněno");
  return (
    <>
      <span className="muted">Geometrie:</span> {name(from)} → {name(to)}
    </>
  );
}

function Changes({ version, previous }: { version: Version; previous?: Version }) {
  if (!previous) return <span className="muted">první záznam v registru</span>;
  if (version.changed.length === 0) return <span className="muted">beze změny zobrazených údajů</span>;
  return (
    <ul>
      {version.changed.map((attribute) => (
        <li key={attribute}>
          {attribute === "geometry" ? (
            <GeometryChange from={previous.geom_kind} to={version.geom_kind} />
          ) : (
            <>
              <span className="muted">{LABELS[attribute]}:</span>{" "}
              {formatValue(attribute, previous.attributes[attribute])} →{" "}
              {formatValue(attribute, version.attributes[attribute])}
            </>
          )}
        </li>
      ))}
    </ul>
  );
}

interface Props {
  code: number;
  month: Month;
  range: DatasetRange;
  onGoToMonth: (month: Month) => void;
  onClose: () => void;
}

export default function BuildingDetail({ code, month, range, onGoToMonth, onClose }: Props) {
  const [building, setBuilding] = useState<Building | null>(null);
  const [failed, setFailed] = useState(false);

  useEffect(() => {
    const request = new AbortController();
    fetch(`/api/buildings/${code}`, { signal: request.signal })
      .then((response) => {
        if (!response.ok) throw new Error(`HTTP ${response.status}`);
        return response.json() as Promise<Building>;
      })
      .then(setBuilding)
      .catch(() => {
        if (!request.signal.aborted) setFailed(true);
      });
    return () => request.abort();
  }, [code]);

  // the version shown on the map in the chosen month
  const current = building?.versions.find(
    (v) => v.start_month <= month && (v.end_month === null || month < v.end_month),
  );
  const lastVersion = building?.versions[building.versions.length - 1];
  const filled = current ? Object.keys(LABELS).filter((a) => current.attributes[a] !== null).length : 0;

  return (
    <aside className="detail" aria-label="Detail budovy">
      <header>
        <div>
          <h2>{building ? title(building) : "Budova"}</h2>
          <div className="muted">kód stavebního objektu v RÚIAN: {code}</div>
        </div>
        <button className="close" onClick={onClose} aria-label="Zavřít detail">
          ✕
        </button>
      </header>

      {failed && <p className="notice">Detail budovy se nepodařilo načíst.</p>}
      {!building && !failed && <p>Načítání…</p>}

      {building && lastVersion && (
        <>
          {lastVersion.end_reason === "removed" && (
            <p className="notice">Budova zanikla v registru v {formatMonth(lastVersion.end_month!, range)}.</p>
          )}

          <h3>Atributy k {formatMonth(month, range)}</h3>
          {current ? (
            <>
              <p className="muted">
                vyplněno {filled} z {Object.keys(LABELS).length}
                {month < range.first_snapshot_month && "; převzato z prvního záznamu v registru, dřívější podoba není známa"}
              </p>
              {current.geom_kind === null && <p className="notice">Registr pro tuto verzi nemá polohu, na mapě proto není.</p>}
              <dl>
                {Object.entries(LABELS).map(([attribute, label]) => {
                  const value = current.attributes[attribute];
                  return [
                    <dt key={`${attribute}-label`}>{label}</dt>,
                    <dd key={attribute} className={value === null ? "muted" : undefined}>
                      {formatValue(attribute, value)}
                    </dd>,
                  ];
                })}
              </dl>
            </>
          ) : (
            <p className="muted">Ve vybraném období budova na mapě není. Vyberte některou z verzí níže.</p>
          )}

          <h3>Historie verzí ({building.versions.length})</h3>
          <table className="versions">
            <thead>
              <tr>
                <th>Platí od</th>
                <th>Platí do</th>
                <th>Co se změnilo</th>
              </tr>
            </thead>
            <tbody>
              {building.versions.map((version, i) => (
                <tr
                  key={version.valid_from}
                  className={version === current ? "current" : undefined}
                  aria-current={version === current || undefined}
                  onClick={() => onGoToMonth(monthOf(version.valid_from))}
                >
                  <td className="date">
                    {/* a button, so that versions can be chosen from the keyboard; the row handles the click */}
                    <button>{formatMonth(monthOf(version.valid_from), range)}</button>
                  </td>
                  <td className="date">{version.valid_to ? formatMonth(monthOf(version.valid_to), range) : "dosud"}</td>
                  <td>
                    <Changes version={version} previous={building.versions[i - 1]} />
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
          <p className="muted">Klik na řádek vybere verzi a přesune časový posuvník na její začátek.</p>
        </>
      )}
    </aside>
  );
}
