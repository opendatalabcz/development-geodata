/** Month number as in the database: year * 12 + month - 1 (January = 0). */
export type Month = number;

export interface DatasetRange {
  first_month: Month;
  first_snapshot_month: Month;
  last_snapshot_month: Month;
}

/** Slider positions: the December of each year before the first snapshot, then every month. */
export function buildTimeline(range: DatasetRange): Month[] {
  const positions: Month[] = [];
  for (let year = Math.floor(range.first_month / 12); year * 12 + 11 < range.first_snapshot_month; year++) {
    positions.push(year * 12 + 11);
  }
  for (let m = range.first_snapshot_month; m <= range.last_snapshot_month; m++) positions.push(m);
  return positions;
}

/** Before the first snapshot a position stands for a whole year. */
export function formatMonth(m: Month, range: DatasetRange): string {
  const year = Math.floor(m / 12);
  if (m < range.first_snapshot_month) return String(year);
  return `${String((m % 12) + 1).padStart(2, "0")}/${year}`;
}
