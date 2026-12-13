"""Changes in the registry for the Změny page: buildings new in the registry, removed and changed.

Changes are dated by the registry's snapshots, not by completion: a building is new in the month its
first version appears in a snapshot, removed in the month of the first snapshot without it, and
changed in the month of a version whose shown attributes or geometry differ from the previous one.
The first snapshot has nothing to compare with, so changes start in the month after it.
"""

import psycopg
from psycopg.rows import dict_row

from building_detail import ATTRIBUTES, CODED_ATTRIBUTES
from coloring import in_area
from month_counts import to_month

REGISTERED = to_month("valid_from")
LIST_LIMIT = 100
ARRAY_ATTRIBUTES = ("house_numbers", "parcel_ids")
# what the list shows, in this order within a month: new and removed buildings, then a change of one
# attribute or of the geometry (named as in `changed`)
KINDS = ("new", "removed", *ATTRIBUTES, "geometry")
# classes of the map that have rows in the list
CLASSES = ("new", "removed", "changed")


def as_text(version: str, attribute: str) -> str:
    """SQL for the value of an attribute of a version as text; lists sorted and joined."""
    if attribute in ARRAY_ATTRIBUTES:
        return f"(SELECT string_agg(x, ', ' ORDER BY x) FROM unnest({version}.{attribute}) x)"
    return f"{version}.{attribute}::text"


# before and after of every attribute and of the kind of geometry
COMPARED = ",\n".join(
    [f"('{a}', {as_text('p', a)}, {as_text('v', a)})" for a in ATTRIBUTES]
    + ["('geometry', p.geom_kind, v.geom_kind)"]
)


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
    conn: psycopg.Connection,
    start: int,
    end: int,
    area: tuple[str, int] | None,
    classes: list[str] | None = None,
    offset: int = 0,
) -> dict:
    """Changes in the months `start` to `end` in the classes of the map, and one page of those in
    `classes` (all without it) from the newest. A new or removed building is one row; a changed
    building has a row for each attribute in which one value replaced another, and one for a change of
    its geometry. As on the map, a building new or removed in the period is not changed in it, and a
    value filled in where there was none, or taken away, makes a building changed but is not listed.
    `counts` has the rows of each class and `changed` the buildings the map shows as changed."""
    start, end = period(conn, start, end)
    params: dict = {"start": start, "end": end, "offset": offset, "limit": LIST_LIMIT, "order": list(KINDS)}
    params["classes"] = list(classes) if classes is not None else list(CLASSES)
    where_area = in_area(area, params)
    in_period = "BETWEEN %(start)s AND %(end)s"
    # buildings the map shows as changed, not new or removed
    only_changed = f"""NOT EXISTS (SELECT FROM building_version o WHERE o.code = v.code AND (
        o.changed IS NULL AND {to_month("o.valid_from")} {in_period}
        OR o.end_reason = 'removed' AND o.end_month {in_period}))"""
    # one row per listed change; a version that changes two attributes gives two rows
    events = f"""events AS (
        SELECT 'new' AS class, 'new' AS kind, {REGISTERED} AS month, id, NULL AS before, NULL AS after
        FROM building_version WHERE {where_area} AND changed IS NULL AND {REGISTERED} {in_period}
        UNION ALL
        SELECT 'removed', 'removed', end_month, id, NULL, NULL
        FROM building_version WHERE {where_area} AND end_reason = 'removed' AND end_month {in_period}
        UNION ALL
        SELECT 'changed', c.kind, v.start_month, v.id, c.before, c.after
        FROM (SELECT * FROM building_version v
              WHERE {where_area} AND changed <> '{{}}' AND start_month {in_period} AND {only_changed}) v
        JOIN building_version p ON p.code = v.code AND p.valid_to = v.valid_from,
        LATERAL (VALUES {COMPARED}) c (kind, before, after)
        WHERE c.kind = ANY (v.changed) AND c.before IS NOT NULL AND c.after IS NOT NULL)"""
    with conn.cursor(row_factory=dict_row) as cur:
        counts = {c: 0 for c in CLASSES}
        for row in cur.execute(f"WITH {events} SELECT class, count(*) FROM events GROUP BY class", params):
            counts[row["class"]] = row["count"]
        changed = cur.execute(
            f"""SELECT count(DISTINCT code) FROM building_version v
                WHERE {where_area} AND changed <> '{{}}' AND start_month {in_period} AND {only_changed}""",
            params,
        ).fetchone()["count"]
        rows = cur.execute(
            f"""WITH {events}
                SELECT e.kind, e.month, e.before, e.after, v.code, v.house_numbers,
                       v.usage_type_code AS usage, ST_X(c) AS lng, ST_Y(c) AS lat
                FROM events e
                JOIN building_version v ON v.id = e.id
                LEFT JOIN LATERAL ST_Transform(ST_PointOnSurface(v.geom_3857), 4326) c ON true
                WHERE e.class = ANY (%(classes)s)
                ORDER BY e.month DESC, array_position(%(order)s, e.kind), v.code
                OFFSET %(offset)s LIMIT %(limit)s""",
            params,
        ).fetchall()
        names = {
            (row["attribute"], row["code"]): row["name"]
            for row in cur.execute("SELECT attribute, code, name FROM codelist_value")
        }

    def value(attribute: str, text: str | None):
        if text is None:
            return None
        if attribute in CODED_ATTRIBUTES:
            return names.get((attribute, int(text)), f"kód {text}")
        if attribute in ("floor_count", "unit_count"):
            return int(text)
        if attribute == "built_up_area":
            return float(text)
        return text

    items = []
    for row in rows:
        item = {
            "kind": row["kind"],
            "month": row["month"],
            "code": row["code"],
            "house_numbers": sorted(row["house_numbers"] or []),
            "usage": value("usage_type_code", None if row["usage"] is None else str(row["usage"])),
            "center": [row["lng"], row["lat"]] if row["lng"] is not None else None,
        }
        if row["kind"] not in ("new", "removed"):
            item["before"], item["after"] = value(row["kind"], row["before"]), value(row["kind"], row["after"])
        items.append(item)
    listed = sum(counts[c] for c in params["classes"])
    return {"from": start, "to": end, "counts": counts, "changed": changed, "listed": listed, "offset": offset, "items": items}
