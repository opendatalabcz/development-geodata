import { Fragment, useState } from "react";
import type { Attribute } from "./coloring";
import { emptyFilter, type Filter } from "./filters";
import type { Month } from "./timeline";
import { useJson } from "./useJson";

// values beyond these are behind "další hodnoty"
const SHOWN_VALUES = 6;

const number = (n: number) => n.toLocaleString("cs");

interface Options {
  values?: { code: number; label: string; count: number }[];
  min?: number;
  max?: number;
  missing: number;
}

interface Props {
  month: Month;
  attributes: Attribute[] | null;
  filters: Filter[];
  onFilters: (filters: Filter[]) => void;
}

export default function FilterPanel({ month, attributes, filters, onFilters }: Props) {
  const unused = attributes?.filter((a) => !filters.some((f) => f.attribute === a.name)) ?? [];
  const areas = unused.filter((a) => !a.colorable);
  const others = unused.filter((a) => a.colorable);
  const replace = (i: number, filter: Filter) => onFilters(filters.map((f, j) => (j === i ? filter : f)));

  return (
    <div className="filters">
      {filters.length === 0 && (
        <p className="muted">
          Filtr zvýrazní budovy podle libovolného atributu nebo oblasti; ostatní zůstanou šedě.
        </p>
      )}
      {filters.map((filter, i) => {
        const attribute = attributes?.find((a) => a.name === filter.attribute);
        return (
          <Fragment key={filter.attribute}>
            {i > 0 && <p className="and">a zároveň</p>}
            <FilterCard
              month={month}
              filter={filter}
              label={attribute?.label ?? filter.attribute}
              numeric={attribute?.numeric ?? false}
              onChange={(changed) => replace(i, changed)}
              onRemove={() => onFilters(filters.filter((_, j) => j !== i))}
            />
          </Fragment>
        );
      })}
      <select
        className="add"
        value=""
        onChange={(event) => event.target.value && onFilters([...filters, emptyFilter(event.target.value)])}
      >
        <option value="">+ přidat filtr</option>
        {areas.length > 0 && (
          <optgroup label="Oblast">
            {areas.map((a) => (
              <option key={a.name} value={a.name}>
                {a.label}
              </option>
            ))}
          </optgroup>
        )}
        <optgroup label="Atributy budovy">
          {others.map((a) => (
            <option key={a.name} value={a.name}>
              {a.label}
            </option>
          ))}
        </optgroup>
      </select>
      {filters.length > 0 && (
        <button className="link" onClick={() => onFilters([])}>
          Zrušit všechny filtry
        </button>
      )}
    </div>
  );
}

interface CardProps {
  month: Month;
  filter: Filter;
  label: string;
  numeric: boolean;
  onChange: (filter: Filter) => void;
  onRemove: () => void;
}

function FilterCard({ month, filter, label, numeric, onChange, onRemove }: CardProps) {
  const options = useJson<Options>(`/api/filters/options?attribute=${filter.attribute}&month=${month}`).loaded?.data;
  const [expanded, setExpanded] = useState(false);

  const missing = (
    <label className="option">
      <input type="checkbox" checked={filter.missing} onChange={(event) => onChange({ ...filter, missing: event.target.checked })} />
      <span className="muted">nevyplněno</span>
      <span className="count">{options ? number(options.missing) : ""}</span>
    </label>
  );

  let body;
  if (numeric) {
    const bound = (side: "min" | "max", placeholder: number | undefined) => (
      <input
        type="number"
        aria-label={side === "min" ? `${label} od` : `${label} do`}
        placeholder={placeholder === undefined ? "" : String(placeholder)}
        value={filter[side] ?? ""}
        onChange={(event) => {
          const value = event.target.value === "" ? null : Number(event.target.value);
          if (value === null || Number.isFinite(value)) onChange({ ...filter, [side]: value });
        }}
      />
    );
    body = (
      <>
        <div className="range">
          od {bound("min", options?.min)} do {bound("max", options?.max)}
        </div>
        {missing}
      </>
    );
  } else {
    const values = options?.values ?? [];
    // chosen values stay visible when the list is folded
    const shown = expanded ? values : values.filter((v, i) => i < SHOWN_VALUES || filter.codes.includes(v.code));
    body = (
      <>
        {shown.map((v) => (
          <label key={v.code} className="option">
            <input
              type="checkbox"
              checked={filter.codes.includes(v.code)}
              onChange={(event) =>
                onChange({
                  ...filter,
                  codes: event.target.checked ? [...filter.codes, v.code] : filter.codes.filter((c) => c !== v.code),
                })
              }
            />
            <span>{v.label}</span>
            <span className="count">{number(v.count)}</span>
          </label>
        ))}
        {values.length > shown.length && (
          <button className="link" onClick={() => setExpanded(true)}>
            … další hodnoty ({values.length - shown.length})
          </button>
        )}
        {expanded && values.length > SHOWN_VALUES && (
          <button className="link" onClick={() => setExpanded(false)}>
            méně hodnot
          </button>
        )}
        {missing}
      </>
    );
  }

  return (
    <section className="filter-card" aria-label={`Filtr ${label}`}>
      <header>
        <strong>{label}</strong>
        <button className="link" onClick={onRemove}>
          ✕ odebrat
        </button>
      </header>
      {body}
      {!options && <p className="muted">Načítání…</p>}
    </section>
  );
}
