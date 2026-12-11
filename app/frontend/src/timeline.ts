/** Month number as in the database: year * 12 + month - 1 (January = 0). */
export type Month = number;

export interface DatasetRange {
  first_month: Month;
  first_snapshot_month: Month;
  last_snapshot_month: Month;
}

/** Number of slider positions that stand for a whole year (the years before the first snapshot). */
export function yearlyCount(range: DatasetRange): number {
  const firstYear = Math.floor(range.first_month / 12);
  // a year is yearly only when its December comes before the first snapshot
  const lastYearly = Math.floor((range.first_snapshot_month - 11 - 1) / 12);
  return Math.max(0, lastYearly - firstYear + 1);
}

/** Slider positions: the December of each year before the first snapshot, then every month. */
export function buildTimeline(range: DatasetRange): Month[] {
  const firstYear = Math.floor(range.first_month / 12);
  const positions: Month[] = [];
  for (let i = 0; i < yearlyCount(range); i++) positions.push((firstYear + i) * 12 + 11);
  for (let m = range.first_snapshot_month; m <= range.last_snapshot_month; m++) positions.push(m);
  return positions;
}

/** Slider position that shows month m: before the snapshots, the position of its year. */
export function positionOf(m: Month, range: DatasetRange): number {
  const yearly = yearlyCount(range);
  if (m >= range.first_snapshot_month) return yearly + Math.min(m, range.last_snapshot_month) - range.first_snapshot_month;
  const index = Math.floor(m / 12) - Math.floor(range.first_month / 12);
  // months of the first snapshot's year before the snapshot go to the first snapshot
  return index >= yearly ? yearly : Math.max(0, index);
}

/** Before the first snapshot a position stands for a whole year. */
export function formatMonth(m: Month, range: DatasetRange): string {
  const year = Math.floor(m / 12);
  if (m < range.first_snapshot_month) return String(year);
  return `${String((m % 12) + 1).padStart(2, "0")}/${year}`;
}
