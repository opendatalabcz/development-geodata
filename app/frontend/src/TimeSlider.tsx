import { useEffect, useRef, useState, type KeyboardEvent, type PointerEvent } from "react";
import { formatMonth, positionOf, yearlyCount, type DatasetRange, type Month } from "./timeline";

// Share of the track for the years before the snapshots: there are far more of them than months,
// but the months are what the registry records, so they get the larger part.
const YEARLY_SHARE = 0.4;
// labels closer than this share of the track would overlap
const MIN_TICK_GAP = 0.08;
const MONTH_NAMES = ["led", "úno", "bře", "dub", "kvě", "čvn", "čvc", "srp", "zář", "říj", "lis", "pro"];

interface Props {
  hidden?: boolean;
  timeline: Month[];
  range: DatasetRange;
  /** Position of the thumb. */
  position: number;
  /** The thumb moves while dragging; the map waits for `onSelect`. */
  onDrag: (position: number) => void;
  onSelect: (position: number) => void;
}

/** Splits the track into a part for the yearly positions and a part for the monthly ones. */
function scale(timeline: Month[], range: DatasetRange) {
  const yearly = yearlyCount(range);
  const monthly = timeline.length - yearly;
  const split = yearly === 0 ? 0 : monthly === 0 ? 1 : YEARLY_SHARE;
  return {
    split,
    /** Centre of a position on the track, from 0 to 1. */
    at: (i: number) => (i < yearly ? (split * (i + 0.5)) / yearly : split + ((1 - split) * (i - yearly + 0.5)) / monthly),
    /** Position under a point of the track. */
    positionAt: (f: number) => {
      const clamp = (n: number, count: number) => Math.min(Math.max(Math.floor(n), 0), count - 1);
      return f < split ? clamp((f / split) * yearly, yearly) : yearly + clamp(((f - split) / (1 - split)) * monthly, monthly);
    },
  };
}

/** Track labels: the ends and the first snapshot first, then round years where there is room. */
function ticks(timeline: Month[], range: DatasetRange, at: (i: number) => number) {
  const yearly = yearlyCount(range);
  const wanted = [0, yearly, timeline.length - 1];
  timeline.forEach((m, i) => {
    const year = Math.floor(m / 12);
    if (i < yearly ? year % 50 === 0 : m % 12 === 0 && year % 2 === 0) wanted.push(i);
  });
  const chosen: number[] = [];
  for (const i of wanted) {
    if (i >= timeline.length || chosen.includes(i)) continue;
    if (chosen.every((j) => Math.abs(at(i) - at(j)) >= MIN_TICK_GAP)) chosen.push(i);
  }
  return chosen.map((i) => ({ i, at: at(i), label: i === yearly || i === timeline.length - 1 ? formatMonth(timeline[i], range) : String(Math.floor(timeline[i] / 12)) }));
}

export default function TimeSlider({ hidden, timeline, range, position, onDrag, onSelect }: Props) {
  const track = useRef<HTMLDivElement>(null);
  const thumb = useRef<HTMLDivElement>(null);
  const last = timeline.length - 1;
  const { split, at, positionAt } = scale(timeline, range);
  const yearly = yearlyCount(range);
  // a step is a year before the first snapshot and a month after it
  const stepLabel = (target: number) => (target < yearly ? "rok" : "měsíc");

  const positionUnder = (event: PointerEvent) => {
    const box = track.current!.getBoundingClientRect();
    return positionAt((event.clientX - box.left) / box.width);
  };
  const onKeyDown = (event: KeyboardEvent) => {
    const step = { ArrowLeft: -1, ArrowDown: -1, ArrowRight: 1, ArrowUp: 1, PageDown: -12, PageUp: 12 }[event.key];
    const target = event.key === "Home" ? 0 : event.key === "End" ? last : step !== undefined ? position + step : null;
    if (target === null) return;
    event.preventDefault();
    onSelect(Math.min(Math.max(target, 0), last));
  };

  return (
    <div className="timebar" hidden={hidden}>
      <DatePicker timeline={timeline} range={range} position={position} onSelect={onSelect} />
      <button
        className="step"
        disabled={position <= 0}
        aria-label={`O ${stepLabel(position - 1)} zpět`}
        title={`O ${stepLabel(position - 1)} zpět`}
        onClick={() => onSelect(position - 1)}
      >
        ‹
      </button>
      <div className="slider">
        <div className="parts">
          {split > 0 && <span style={{ width: `${split * 100}%` }}>rekonstrukce z historie (po letech)</span>}
          {split < 1 && <span style={{ width: `${(1 - split) * 100}%` }}>snímky registru RÚIAN (po měsících)</span>}
        </div>
        <div
          className="track"
          ref={track}
          onPointerDown={(event) => {
            event.currentTarget.setPointerCapture(event.pointerId);
            // so that the arrow keys go on from where the track was clicked
            event.preventDefault();
            thumb.current!.focus();
            onDrag(positionUnder(event));
          }}
          onPointerMove={(event) => {
            if (event.currentTarget.hasPointerCapture(event.pointerId)) onDrag(positionUnder(event));
          }}
          onPointerUp={(event) => {
            if (event.currentTarget.hasPointerCapture(event.pointerId)) onSelect(positionUnder(event));
          }}
        >
          <div className="yearly" style={{ width: `${split * 100}%` }} />
          <div className="monthly" style={{ left: `${split * 100}%` }} />
          <div
            className="thumb"
            ref={thumb}
            role="slider"
            tabIndex={0}
            aria-label="Datum"
            aria-valuemin={0}
            aria-valuemax={last}
            aria-valuenow={position}
            aria-valuetext={formatMonth(timeline[position], range)}
            style={{ left: `${at(position) * 100}%` }}
            onKeyDown={onKeyDown}
          />
        </div>
        <div className="ticks">
          {ticks(timeline, range, at).map((tick) => (
            <span key={tick.i} className={tick.i === yearlyCount(range) ? "boundary" : undefined} style={{ left: `${tick.at * 100}%` }}>
              {tick.label}
            </span>
          ))}
        </div>
      </div>
      <button
        className="step"
        disabled={position >= last}
        aria-label={`O ${stepLabel(position + 1)} vpřed`}
        title={`O ${stepLabel(position + 1)} vpřed`}
        onClick={() => onSelect(position + 1)}
      >
        ›
      </button>
    </div>
  );
}

/** The shown date as a button that opens a choice of year and month. */
function DatePicker({ timeline, range, position, onSelect }: Omit<Props, "onDrag" | "hidden">) {
  const [open, setOpen] = useState(false);
  const root = useRef<HTMLDivElement>(null);
  const month = timeline[position];
  const firstYear = Math.floor(range.first_month / 12);
  const lastYear = Math.floor(range.last_snapshot_month / 12);
  const firstMonthlyYear = Math.floor(range.first_snapshot_month / 12);
  const year = Math.floor(month / 12);
  // what is typed stays in the field even while it is not a year of the data
  const [typed, setTyped] = useState(String(year));
  useEffect(() => setTyped(String(year)), [year, open]);

  useEffect(() => {
    if (!open) return;
    const close = (event: Event) => {
      if (event instanceof globalThis.KeyboardEvent ? event.key === "Escape" : !root.current?.contains(event.target as Node)) setOpen(false);
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", close);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", close);
    };
  }, [open]);

  const go = (m: Month) => onSelect(positionOf(m, range));
  const goToYear = (y: number) => go(y < firstMonthlyYear ? y * 12 + 11 : y * 12 + (month % 12));

  return (
    <div className="date-picker" ref={root}>
      <button className="date" aria-expanded={open} aria-haspopup="dialog" onClick={() => setOpen(!open)}>
        {formatMonth(month, range)} <span aria-hidden>▾</span>
      </button>
      {open && (
        <div className="popover" role="dialog" aria-label="Výběr data">
          <div className="year-row">
            <label htmlFor="picker-year">Rok</label>
            <span className="year">
              <button disabled={year <= firstYear} onClick={() => goToYear(year - 1)} aria-label="Předchozí rok">‹</button>
              <input
                id="picker-year"
                type="number"
                min={firstYear}
                max={lastYear}
                value={typed}
                autoFocus
                onChange={(event) => {
                  setTyped(event.target.value);
                  const y = Number(event.target.value);
                  if (Number.isInteger(y) && y >= firstYear && y <= lastYear) goToYear(y);
                }}
              />
              <button disabled={year >= lastYear} onClick={() => goToYear(year + 1)} aria-label="Další rok">›</button>
            </span>
          </div>
          {year >= firstMonthlyYear ? (
            <div className="months">
              {MONTH_NAMES.map((name, i) => {
                const m = year * 12 + i;
                return (
                  <button
                    key={name}
                    aria-pressed={m === month}
                    disabled={m < range.first_snapshot_month || m > range.last_snapshot_month}
                    onClick={() => {
                      go(m);
                      setOpen(false);
                    }}
                  >
                    {name}
                  </button>
                );
              })}
            </div>
          ) : (
            <p className="muted">
              Před {formatMonth(range.first_snapshot_month, range)} jsou data jen po letech: rok ukazuje stav na jeho konci.
            </p>
          )}
        </div>
      )}
    </div>
  );
}
