"""Statistics of an area for the analysis page: summary cards and distributions of attributes.

Everything is about buildings valid in the chosen month, as on the map; buildings without a
completion year are not counted before they appear in the registry.
"""

import psycopg

from coloring import LABELS, NUMERIC, VALID, bucket_sql, class_positions, in_area, map_classes

# order of the distribution charts: the attributes people ask about first
DISTRIBUTION_ORDER = [
    "usage_type_code",
    "building_type_code",
    "construction_type_code",
    "floor_count",
    "unit_count",
    "built_up_area",
    "completion_year",
    "heating_type_code",
    "elevator_code",
    "water_connection_code",
    "sewage_connection_code",
    "gas_connection_code",
]
YEAR = 12  # months


def snapshot(conn: psycopg.Connection, month: int, area: tuple[str, int] | None) -> dict:
    """Values of the summary cards in one month; each average comes with the number of buildings it
    is computed from."""
    params: dict = {"month": month}
    row = conn.execute(
        f"""SELECT count(*),
                   avg(built_up_area), count(built_up_area),
                   percentile_cont(0.5) WITHIN GROUP (ORDER BY floor_count), count(floor_count),
                   sum(unit_count), count(unit_count)
            FROM building_version WHERE {VALID} AND {in_area(area, params)}""",
        params,
    ).fetchone()
    count, area_mean, area_known, floors_median, floors_known, units, units_known = row
    return {
        "count": count,
        "mean_area": {"value": area_mean, "known": area_known},
        "median_floors": {"value": floors_median, "known": floors_known},
        "units": {"value": units, "known": units_known},
    }


def new_and_removed(conn: psycopg.Connection, month: int, area: tuple[str, int] | None, first_snapshot: int) -> dict:
    """Buildings that appeared and were removed in the 12 months up to and including `month`.
    A building appears with its first version; those without a completion year that were in the
    first snapshot were not new then, only first recorded."""
    params: dict = {"from": month - YEAR + 1, "to": month, "first_snapshot": first_snapshot}
    where_area = in_area(area, params)
    new = conn.execute(
        f"""SELECT count(*) FROM building_version v
            WHERE {where_area} AND v.start_month BETWEEN %(from)s AND %(to)s
              AND NOT (v.start_unknown AND v.start_month = %(first_snapshot)s)
              AND NOT EXISTS (SELECT 1 FROM building_version p WHERE p.code = v.code AND p.valid_from < v.valid_from)""",
        params,
    ).fetchone()[0]
    removed = conn.execute(
        f"""SELECT count(*) FROM building_version
            WHERE {where_area} AND end_reason = 'removed' AND end_month BETWEEN %(from)s AND %(to)s""",
        params,
    ).fetchone()[0]
    return {"new": new, "removed": removed}


def summary(conn: psycopg.Connection, month: int, area: tuple[str, int] | None) -> dict:
    """Cards for `month` and for the same month a year earlier. The year earlier is left out when the
    two months lie on different sides of the first snapshot: before it, buildings without a completion
    year are not counted, so the difference would mostly be them."""
    first_month, first_snapshot = conn.execute(
        """SELECT (SELECT min(start_month) FROM building_version),
                  EXTRACT(YEAR FROM first_snapshot)::integer * 12 + EXTRACT(MONTH FROM first_snapshot)::integer - 1
           FROM dataset_info"""
    ).fetchone()
    year_before = month - YEAR
    comparable = year_before >= first_month and (year_before >= first_snapshot) == (month >= first_snapshot)
    return {
        "month": month,
        "current": snapshot(conn, month, area),
        "year_before": snapshot(conn, year_before, area) if comparable else None,
        "last_year": new_and_removed(conn, month, area, first_snapshot),
        # removals are only known from the registry's snapshots
        "removed_known": month - YEAR + 1 >= first_snapshot,
    }


def distributions(conn: psycopg.Connection, month: int, area: tuple[str, int] | None) -> list[dict]:
    """Counts of buildings in the classes the map colours by, for every attribute. Buildings with no
    value are counted apart (`missing`) and are not among the classes."""
    classes = {attribute: map_classes(conn, attribute) for attribute in DISTRIBUTION_ORDER}
    params: dict = {"month": month}
    buckets = [bucket_sql(attribute, classes[attribute], params) for attribute in DISTRIBUTION_ORDER]
    # one pass over the versions: each grouping set counts the classes of one attribute, and
    # GROUPING() tells which one (its bit is 0 for the attribute grouped by)
    rows = conn.execute(
        f"""SELECT GROUPING({", ".join(f"b{i}" for i in range(len(buckets)))}),
                   {", ".join(f"b{i}" for i in range(len(buckets)))}, count(*)
            FROM (SELECT {", ".join(f"{b} AS b{i}" for i, b in enumerate(buckets))}
                  FROM building_version WHERE {VALID} AND {in_area(area, params)}) v
            GROUP BY GROUPING SETS ({", ".join(f"(b{i})" for i in range(len(buckets)))})""",
        params,
    ).fetchall()
    counts = {attribute: [0] * len(classes[attribute]["classes"]) for attribute in DISTRIBUTION_ORDER}
    positions = {attribute: class_positions(classes[attribute]) for attribute in DISTRIBUTION_ORDER}
    last = len(buckets) - 1
    for grouping, *values, count in rows:
        i = next(i for i in range(len(buckets)) if not grouping & (1 << (last - i)))
        attribute = DISTRIBUTION_ORDER[i]
        counts[attribute][positions[attribute][values[i]]] += count
    return [
        {
            "attribute": attribute,
            "label": LABELS[attribute],
            "numeric": attribute in NUMERIC,
            "classes": [
                {"label": c["label"], "role": c["role"], "count": n}
                for c, n in zip(classes[attribute]["classes"][:-1], counts[attribute][:-1])
            ],
            "missing": counts[attribute][-1],
        }
        for attribute in DISTRIBUTION_ORDER
    ]
