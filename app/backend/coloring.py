"""Classes for colouring the map by an attribute, and counts of buildings in them.

Numeric attributes are divided into fixed intervals, the same in all data, so colours can be compared
in time. Categorical attributes have the most frequent values and
"ostatní". Values the registry records as not determined have their own class, separate from values
that are not filled in.
"""

from datetime import datetime

import psycopg

# attribute -> label; the keys are also the names of the attributes in map tiles
CATEGORICAL = {
    "usage_type_code": "Způsob využití",
    "building_type_code": "Typ objektu",
    "construction_type_code": "Druh konstrukce",
    "heating_type_code": "Způsob vytápění",
    "elevator_code": "Výtah",
    "water_connection_code": "Vodovod",
    "sewage_connection_code": "Kanalizace",
    "gas_connection_code": "Plyn",
}
NUMERIC = {
    "floor_count": "Počet podlaží",
    "unit_count": "Počet bytů",
    "built_up_area": "Zastavěná plocha (m²)",
    "completion_year": "Rok dokončení",
}
LABELS = {**NUMERIC, **CATEGORICAL}

SQL_VALUES = {
    **{attribute: attribute for attribute in LABELS},
    "built_up_area": "built_up_area::integer",
    "completion_year": "EXTRACT(YEAR FROM completion_date)::integer",
}

# lower bounds of the classes; None = the first class is open
FIXED_BOUNDS = {
    "floor_count": [0, 2, 3, 4, 5, 7, 10],
    "unit_count": [0, 1, 2, 3, 6, 21, 51],
    "built_up_area": [0, 20, 50, 100, 150, 300, 1000],
    # ends of the registry's older periods of completion: their buildings are dated 31 December of
    # 1919, 1945, 1960, 1970, 1980, 1990 or 2000, so each of those years must end a class
    "completion_year": [None, 1946, 1961, 1981, 2001, 2011, 2021],
}
TOP_VALUES = 6  # more colours cannot be told apart on a map by people with colour blindness
UNDETERMINED = ("Nezjištěno", "Nedefinováno")

VALID = "start_month <= %(month)s AND (end_month IS NULL OR %(month)s < end_month)"
AREA_COLUMNS = {"municipality": "municipality_code", "district": "district_code"}


def in_area(area: tuple[str, int] | None, params: dict) -> str:
    """SQL condition that a version lies in `area` (kind, code), true without an area."""
    if area is None:
        return "true"
    params["area_code"] = area[1]
    return f"{AREA_COLUMNS[area[0]]} = %(area_code)s"


def interval_label(low: int | None, next_low: int | None) -> str:
    if next_low is None:
        return f"{low}+"
    if low is None:
        return f"do {next_low - 1}"
    return str(low) if next_low == low + 1 else f"{low}–{next_low - 1}"


def numeric_classes(attribute: str) -> dict:
    bounds = FIXED_BOUNDS[attribute]
    classes = [
        {"role": "interval", "label": interval_label(low, next_low)}
        for low, next_low in zip(bounds, [*bounds[1:], None])
    ]
    return {"breaks": bounds[1:], "classes": [*classes, {"role": "missing", "label": "nevyplněno"}]}


_categorical: dict[tuple[datetime, str], dict] = {}


def categorical_classes(conn: psycopg.Connection, attribute: str) -> dict:
    """The most frequent values are chosen from all versions, so colours do not change with time.
    Kept until the next import."""
    imported_at = conn.execute("SELECT imported_at FROM dataset_info").fetchone()[0]
    if (imported_at, attribute) not in _categorical:
        if any(key[0] != imported_at for key in _categorical):
            _categorical.clear()
        _categorical[(imported_at, attribute)] = ranked_classes(conn, attribute)
    return _categorical[(imported_at, attribute)]


def ranked_classes(conn: psycopg.Connection, attribute: str) -> dict:
    values = conn.execute(
        f"""SELECT c.code, c.name
            FROM building_version v JOIN codelist_value c ON c.attribute = %s AND c.code = v.{attribute}
            GROUP BY c.code, c.name ORDER BY count(*) DESC, c.code""",
        (attribute,),
    ).fetchall()
    undetermined = [(code, name) for code, name in values if name in UNDETERMINED]
    known = [(code, name) for code, name in values if name not in UNDETERMINED]
    classes = [{"role": "value", "label": name, "codes": [code]} for code, name in known[:TOP_VALUES]]
    if known[TOP_VALUES:]:
        classes.append({"role": "other", "label": "ostatní", "codes": [code for code, _ in known[TOP_VALUES:]]})
    if undetermined:
        label = " / ".join(name.lower() for _, name in undetermined)
        classes.append({"role": "undetermined", "label": label, "codes": [code for code, _ in undetermined]})
    return {"breaks": None, "classes": [*classes, {"role": "missing", "label": "nevyplněno"}]}


def map_classes(conn: psycopg.Connection, attribute: str) -> dict:
    """`breaks` are the lower bounds of the second and later intervals, None for a categorical
    attribute. The last class is always for values that are not filled in."""
    if attribute in NUMERIC:
        return numeric_classes(attribute)
    return categorical_classes(conn, attribute)


def bucket_sql(attribute: str, classes: dict, params: dict) -> str:
    """SQL expression that class_positions() turns into the class of a version: the interval of a
    numeric value, the code of a categorical one, NULL when the value is not filled in."""
    if classes["breaks"]:
        params[f"{attribute}_breaks"] = classes["breaks"]
        return f"width_bucket({SQL_VALUES[attribute]}, %({attribute}_breaks)s::integer[])"
    if classes["breaks"] is not None:  # a single interval
        return f"CASE WHEN {SQL_VALUES[attribute]} IS NOT NULL THEN 0 END"
    return SQL_VALUES[attribute]


def class_positions(classes: dict) -> dict:
    """Index in `classes` of each value of bucket_sql()."""
    position = {None: len(classes["classes"]) - 1}
    for i, c in enumerate(classes["classes"][:-1]):
        position.update({code: i for code in c.get("codes", [i])})
    return position


def class_counts(
    conn: psycopg.Connection,
    month: int,
    bbox: tuple[float, float, float, float],
    attribute: str | None,
    classes: dict | None,
    state: str = "0",
    state_params: dict | None = None,
    area: tuple[str, int] | None = None,
) -> dict:
    """Buildings valid in `month`, in all data and in the map view (`bbox`: west, south, east, north
    in degrees), only in `area` if given. `state` is an SQL expression of the filter state (0 = match, 1 = cannot be
    determined, 2 = no match); with filters there are counts in each state, and the counts in the
    classes of an attribute are only of the matching buildings."""
    params = {"month": month, "west": bbox[0], "south": bbox[1], "east": bbox[2], "north": bbox[3], **(state_params or {})}
    bucket = "NULL::integer" if attribute is None else bucket_sql(attribute, classes, params)
    rows = conn.execute(
        f"""WITH view AS (
                SELECT ST_Transform(ST_MakeEnvelope(%(west)s, %(south)s, %(east)s, %(north)s, 4326), 3857) AS box
            )
            SELECT {bucket} AS bucket, count(*),
                   count(*) FILTER (WHERE geom_3857 && view.box),
                   count(*) FILTER (WHERE geom_3857 IS NULL),
                   {state} AS state
            FROM building_version, view
            WHERE {VALID} AND {in_area(area, params)}
            GROUP BY 1, 5""",
        params,
    ).fetchall()
    result = {
        "total": sum(row[1] for row in rows),
        "in_view": sum(row[2] for row in rows),
        "without_location": sum(row[3] for row in rows),
        "classes": None,
        "states": None,
    }
    if state != "0":
        states = [{"total": 0, "in_view": 0} for _ in range(3)]
        for _, total, in_view, _, row_state in rows:
            states[row_state]["total"] += total
            states[row_state]["in_view"] += in_view
        result["states"] = states
    if attribute is not None:
        position = class_positions(classes)
        counts = [{"total": 0, "in_view": 0} for _ in classes["classes"]]
        for bucket_value, total, in_view, _, row_state in rows:
            if row_state != 0:
                continue
            counts[position[bucket_value]]["total"] += total
            counts[position[bucket_value]]["in_view"] += in_view
        result["classes"] = counts
    return result
