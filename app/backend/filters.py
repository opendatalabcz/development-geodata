"""Filters of buildings by attributes, and the values a filter can offer.

A filter keeps a building whose value is one of the chosen codes, or lies in the chosen range; with
`missing` also one whose value is not filled in. Filters of different attributes must all hold. A
building matches when every filter holds, cannot be determined when no filter is contradicted by a
known value but some filtered value is missing, and does not match otherwise.
"""

import json

import psycopg

from coloring import LABELS, NUMERIC, SQL_VALUES, VALID, in_area

MATCH, UNDETERMINED, NO_MATCH = 0, 1, 2


class FilterError(ValueError):
    pass


def parse_filters(text: str | None) -> list[dict]:
    """Filters from their JSON: [{"attribute", "codes", "min", "max", "missing"}, ...]."""
    if not text:
        return []
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as error:
        raise FilterError("filters are not valid JSON") from error
    if not isinstance(raw, list):
        raise FilterError("filters must be a list")
    filters = []
    for item in raw:
        if not isinstance(item, dict) or item.get("attribute") not in LABELS:
            raise FilterError("unknown filter attribute")
        codes, low, high = item.get("codes") or [], item.get("min"), item.get("max")
        if not all(isinstance(code, int) for code in codes):
            raise FilterError("codes must be integers")
        if not all(bound is None or isinstance(bound, (int, float)) for bound in (low, high)):
            raise FilterError("bounds must be numbers")
        filters.append({"attribute": item["attribute"], "codes": codes, "min": low, "max": high,
                        "missing": bool(item.get("missing"))})
    return filters


def state_sql(filters: list[dict], params: dict) -> str:
    """SQL expression of MATCH, UNDETERMINED or NO_MATCH; adds its parameters to `params`."""
    if not filters:
        return str(MATCH)
    holds, contradicted = [], []
    for i, f in enumerate(filters):
        value = SQL_VALUES[f["attribute"]]
        if f["attribute"] in NUMERIC:
            bounds = []
            for side, operator in (("min", ">="), ("max", "<=")):
                if f[side] is not None:
                    params[f"f{i}_{side}"] = f[side]
                    bounds.append(f"{value} {operator} %(f{i}_{side})s::numeric")
            known_holds = " AND ".join(bounds) if bounds else "false"
        else:
            params[f"f{i}_codes"] = f["codes"]
            known_holds = f"{value} = ANY(%(f{i}_codes)s::integer[])"
        holds.append(f"CASE WHEN {value} IS NOT NULL THEN {known_holds} ELSE {str(f['missing']).lower()} END")
        contradicted.append(f"({value} IS NOT NULL AND NOT ({known_holds}))")
    return f"""CASE WHEN {" AND ".join(holds)} THEN {MATCH}
                    WHEN {" OR ".join(contradicted)} THEN {NO_MATCH} ELSE {UNDETERMINED} END"""


def filter_options(conn: psycopg.Connection, attribute: str, month: int, area: tuple[str, int] | None = None) -> dict:
    """Values to choose from, with the number of buildings valid in `month` (in `area` if given).
    Values come from all versions and keep their order in time, so the list does not jump while
    the slider moves."""
    value = SQL_VALUES[attribute]
    params = {"month": month, "attribute": attribute}
    counted = f"{VALID} AND {in_area(area, params)}"
    missing = conn.execute(
        f"SELECT count(*) FROM building_version WHERE {value} IS NULL AND {counted}", params
    ).fetchone()[0]
    if attribute in NUMERIC:
        low, high = conn.execute(f"SELECT min({value}), max({value}) FROM building_version").fetchone()
        return {"min": low, "max": high, "missing": missing}
    rows = conn.execute(
        f"""SELECT v.value, coalesce(n.name, v.value::text), count(*) FILTER (WHERE {counted})
            FROM (SELECT {value} AS value, start_month, end_month, municipality_code, district_code
                  FROM building_version) v
            LEFT JOIN codelist_value n ON n.attribute = %(attribute)s AND n.code = v.value
            WHERE v.value IS NOT NULL
            GROUP BY v.value, n.name
            ORDER BY count(*) DESC, v.value""",
        params,
    ).fetchall()
    return {"values": [{"code": code, "label": label, "count": count} for code, label, count in rows],
            "missing": missing}
