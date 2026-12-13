"""Changes in the registry for the Změny page: buildings new in the registry, removed and changed.

Changes are dated by the registry's snapshots, not by completion: a building is new in the month its
first version appears in a snapshot, removed in the month of the first snapshot without it, and
changed in the month of a version whose shown attributes or geometry differ from the previous one.
The first snapshot has nothing to compare with, so changes start in the month after it.
"""

import psycopg
from psycopg.rows import dict_row

from coloring import in_area
from month_counts import to_month

REGISTERED = to_month("valid_from")
LIST_LIMIT = 100
# what the list shows, in this order within a month
KINDS = ("new", "removed", "usage", "floors")


def snapshot_months(conn: psycopg.Connection) -> tuple[int, int]:
    return conn.execute(
        f"SELECT {to_month('first_snapshot')}, {to_month('last_snapshot')} FROM dataset_info"
    ).fetchone()


def timeline(conn: psycopg.Connection, area: tuple[str, int] | None) -> dict:
    """New, removed and changed buildings in every month from the month after the first snapshot."""
    first_snapshot, last_snapshot = snapshot_months(conn)
    params: dict = {"first": first_snapshot + 1, "last": last_snapshot}
    rows = conn.execute(
        f"""SELECT month, count(*) FILTER (WHERE kind = 'new'), count(*) FILTER (WHERE kind = 'removed'),
                   count(*) FILTER (WHERE kind = 'changed')
            FROM (SELECT CASE WHEN changed IS NULL THEN {REGISTERED} ELSE start_month END AS month,
                         CASE WHEN changed IS NULL THEN 'new' ELSE 'changed' END AS kind
                  FROM building_version
                  WHERE {in_area(area, params)} AND (changed IS NULL OR changed <> '{{}}')
                  UNION ALL
                  SELECT end_month, 'removed' FROM building_version
                  WHERE {in_area(area, params)} AND end_reason = 'removed') events
            WHERE month BETWEEN %(first)s AND %(last)s
            GROUP BY month""",
        params,
    ).fetchall()
    months = last_snapshot - first_snapshot
    series = {"new": [0] * months, "removed": [0] * months, "changed": [0] * months}
    for month, new, removed, changed in rows:
        i = month - first_snapshot - 1
        series["new"][i], series["removed"][i], series["changed"][i] = new, removed, changed
    return {"first_month": first_snapshot + 1, **series}


def period(conn: psycopg.Connection, start: int, end: int) -> tuple[int, int]:
    """The months `start` to `end` (both included), kept within the months that have changes."""
    first_snapshot, last_snapshot = snapshot_months(conn)
    return max(start, first_snapshot + 1), min(end, last_snapshot)


def change_list(
    conn: psycopg.Connection, start: int, end: int, area: tuple[str, int] | None, offset: int = 0
) -> dict:
    """Counts of changes in the months `start` to `end`, and one page of the listed ones from the
    newest: new and removed buildings, and changes of usage and of the number of floors from one
    value to another (a value filled in where there was none only counts among changed buildings).
    `counts.changed` are the buildings the map shows as changed: with a change of shown attributes or
    geometry, and neither new nor removed in the period."""
    start, end = period(conn, start, end)
    params: dict = {"start": start, "end": end, "offset": offset, "limit": LIST_LIMIT}
    where_area = in_area(area, params)
    in_period = "BETWEEN %(start)s AND %(end)s"
    # one row per listed change; a version that changes usage and floors gives two rows
    events = f"""events AS (
        SELECT 'new' AS kind, {REGISTERED} AS month, id, NULL::integer AS before, NULL::integer AS after
        FROM building_version WHERE {where_area} AND changed IS NULL AND {REGISTERED} {in_period}
        UNION ALL
        SELECT 'removed', end_month, id, NULL, NULL
        FROM building_version WHERE {where_area} AND end_reason = 'removed' AND end_month {in_period}
        UNION ALL
        SELECT c.kind, v.start_month, v.id, c.before, c.after
        FROM (SELECT * FROM building_version
              WHERE {where_area} AND changed <> '{{}}' AND start_month {in_period}) v
        JOIN building_version p ON p.code = v.code AND p.valid_to = v.valid_from,
        LATERAL (VALUES ('usage', p.usage_type_code::integer, v.usage_type_code::integer),
                        ('floors', p.floor_count, v.floor_count)) c (kind, before, after)
        WHERE c.before <> c.after)"""
    with conn.cursor(row_factory=dict_row) as cur:
        counts = {kind: 0 for kind in KINDS}
        for row in cur.execute(f"WITH {events} SELECT kind, count(*) FROM events GROUP BY kind", params):
            counts[row["kind"]] = row["count"]
        # as on the map, a building new or removed in the period is not counted as changed
        counts["changed"] = cur.execute(
            f"""SELECT count(DISTINCT code) FROM building_version v
                WHERE {where_area} AND changed <> '{{}}' AND start_month {in_period}
                  AND NOT EXISTS (SELECT FROM building_version p WHERE p.code = v.code AND (
                      p.changed IS NULL AND {to_month("p.valid_from")} {in_period}
                      OR p.end_reason = 'removed' AND p.end_month {in_period}))""",
            params,
        ).fetchone()["count"]
        rows = cur.execute(
            f"""WITH {events}
                SELECT e.kind, e.month, e.before, e.after, v.code, v.house_numbers,
                       v.usage_type_code AS usage, ST_X(c) AS lng, ST_Y(c) AS lat
                FROM events e
                JOIN building_version v ON v.id = e.id
                LEFT JOIN LATERAL ST_Transform(ST_PointOnSurface(v.geom_3857), 4326) c ON true
                ORDER BY e.month DESC, array_position(%(kinds)s, e.kind), v.code
                OFFSET %(offset)s LIMIT %(limit)s""",
            {**params, "kinds": list(KINDS)},
        ).fetchall()
        names = {
            row["code"]: row["name"]
            for row in cur.execute("SELECT code, name FROM codelist_value WHERE attribute = 'usage_type_code'")
        }

    usage_name = lambda code: None if code is None else names.get(code, f"kód {code}")
    items = []
    for row in rows:
        item = {
            "kind": row["kind"],
            "month": row["month"],
            "code": row["code"],
            "house_numbers": sorted(row["house_numbers"] or []),
            "usage": usage_name(row["usage"]),
            "center": [row["lng"], row["lat"]] if row["lng"] is not None else None,
        }
        if row["kind"] == "usage":
            item["before"], item["after"] = usage_name(row["before"]), usage_name(row["after"])
        elif row["kind"] == "floors":
            item["before"], item["after"] = row["before"], row["after"]
        items.append(item)
    listed = sum(counts[kind] for kind in KINDS)
    return {"from": start, "to": end, "counts": counts, "listed": listed, "offset": offset, "items": items}
