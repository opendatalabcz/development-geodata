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


# Completion dates on 31 December of these years stand for the registry's older periods of
# completion ("do 1919", "1920–1945", …), not for the year. Single years are only known from 2001.
FIRST_EXACT_YEAR = 2001
PERIODS = [  # lower bound, label; buildings dated 31 Dec 1945 belong to 1920–1945, and so on
    (None, "do 1919"),
    (1920, "1920–45"),
    (1946, "1946–60"),
    (1961, "1961–70"),
    (1971, "1971–80"),
    (1981, "1981–90"),
    (1991, "1991–2000"),
    (2001, "2001–10"),
    (2011, "2011–20"),
    (2021, "od 2021"),
]
USAGE_GROUPS = {  # codes of usage_type_code, the most frequent ones; the rest is "ostatní"
    "rodinný dům": [7],
    "bytový dům": [6],
    "garáž": [18],
    "rodinná rekreace": [8],
    "výroba a sklad": [12],
}
MATERIAL_GROUPS = {  # codes of construction_type_code
    "zdivo (cihly, kámen)": [1, 2, 3, 5, 10],
    "stěnové panely": [4, 41, 42, 43],
    "dřevo": [6, 61, 62, 63, 64, 65, 66],
    "monolit": [11],
    "jiné": [7],
    "nezjištěno": [8, 9],
}


def group_sql(column: str, groups: dict[str, list[int]], rest: int) -> str:
    """SQL expression giving the index of the group of `column`'s code; `rest` is the index for
    every other code and for no code."""
    cases = " ".join(f"WHEN {column} = ANY(ARRAY{codes}) THEN {i}" for i, codes in enumerate(groups.values()))
    return f"CASE {cases} ELSE {rest} END"


def construction(conn: psycopg.Connection, month: int, area: tuple[str, int] | None) -> dict:
    """Buildings valid in `month` by their period of completion, split by usage and by the material
    of construction, and their number per year of completion from 2001."""
    params: dict = {"month": month, "first_year": FIRST_EXACT_YEAR,
                    "period_bounds": [low for low, _ in PERIODS[1:]]}
    where = f"{VALID} AND {in_area(area, params)}"
    year = "EXTRACT(YEAR FROM completion_date)::integer"
    period = f"width_bucket({year}, %(period_bounds)s::integer[])"
    total, with_year = conn.execute(
        f"SELECT count(*), count(completion_date) FROM building_version WHERE {where}", params
    ).fetchone()

    def by_period(column: str, groups: dict[str, list[int]], rest: int, condition: str) -> list[list[int]]:
        rows = conn.execute(
            f"""SELECT {period}, {group_sql(column, groups, rest)}, count(*) FROM building_version
                WHERE {where} AND completion_date IS NOT NULL {condition} GROUP BY 1, 2""",
            params,
        ).fetchall()
        counts = [[0] * max(len(groups), rest + 1) for _ in PERIODS]
        for i, group, count in rows:
            counts[i][group] += count
        return counts

    usage_labels = [*USAGE_GROUPS, "ostatní"]
    usage = by_period("usage_type_code", USAGE_GROUPS, len(USAGE_GROUPS), "")
    material = by_period("construction_type_code", MATERIAL_GROUPS, list(MATERIAL_GROUPS).index("jiné"),
                         "AND construction_type_code IS NOT NULL")

    last_year = month // 12
    per_year = dict(conn.execute(
        f"""SELECT {year}, count(*) FROM building_version
            WHERE {where} AND {year} >= %(first_year)s GROUP BY 1""",
        params,
    ).fetchall())

    return {
        "total": total,
        "with_year": with_year,
        # "ostatní" also has the buildings whose usage is not filled in
        "usage_groups": usage_labels,
        "material_groups": list(MATERIAL_GROUPS),
        # periods that start after the chosen month are left out
        "periods": [
            {"label": label, "usage": usage[i], "material": material[i]}
            for i, (low, label) in enumerate(PERIODS) if low is None or low <= last_year
        ],
        "years": [{"year": y, "count": per_year.get(y, 0)} for y in range(FIRST_EXACT_YEAR, last_year + 1)],
    }
