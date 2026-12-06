"""Detail of one building: all its versions and what changed between them."""

import psycopg
from psycopg.rows import dict_row

CODED_ATTRIBUTES = (
    "building_type_code",
    "usage_type_code",
    "construction_type_code",
    "water_connection_code",
    "sewage_connection_code",
    "gas_connection_code",
    "elevator_code",
    "heating_type_code",
)
ATTRIBUTES = (
    *CODED_ATTRIBUTES,
    "floor_count",
    "unit_count",
    "built_up_area",
    "completion_date",
    "house_numbers",
    "parcel_ids",
)

# geometry_changed is NULL for the first version
VERSIONS_QUERY = f"""
SELECT
    valid_from, valid_to, end_reason, start_month, end_month, geom_kind,
    {", ".join(ATTRIBUTES)},
    CASE WHEN row_number() OVER versions > 1 THEN
        ST_AsBinary(geom_3857) IS DISTINCT FROM lag(ST_AsBinary(geom_3857)) OVER versions
    END AS geometry_changed
FROM building_version
WHERE code = %s
WINDOW versions AS (ORDER BY valid_from)
ORDER BY valid_from
"""


def building_detail(conn: psycopg.Connection, code: int) -> dict | None:
    """Versions from the oldest, with code list values as names, or None for an unknown building.
    `changed` lists the attributes that differ from the previous version, and "geometry"."""
    with conn.cursor(row_factory=dict_row) as cur:
        building = cur.execute(
            """SELECT b.code, m.name AS municipality
               FROM building b JOIN municipality m ON m.code = b.municipality_code
               WHERE b.code = %s""",
            (code,),
        ).fetchone()
        if building is None:
            return None
        rows = cur.execute(VERSIONS_QUERY, (code,)).fetchall()
        names = {
            (row["attribute"], row["code"]): row["name"]
            for row in cur.execute("SELECT attribute, code, name FROM codelist_value")
        }

    versions = []
    previous = None
    for row in rows:
        for attribute in ("house_numbers", "parcel_ids"):
            row[attribute] = sorted(row[attribute] or []) or None
        changed = []
        if previous is not None:
            changed = [a for a in ATTRIBUTES if row[a] != previous[a]]
            if row["geometry_changed"]:
                changed.append("geometry")
        attributes = {a: row[a] for a in ATTRIBUTES}
        for a in CODED_ATTRIBUTES:
            if row[a] is not None:
                attributes[a] = names.get((a, row[a]), f"kód {row[a]}")
        versions.append({
            "valid_from": row["valid_from"],
            "valid_to": row["valid_to"],
            "end_reason": row["end_reason"],
            "start_month": row["start_month"],
            "end_month": row["end_month"],
            "geom_kind": row["geom_kind"],
            "attributes": attributes,
            "changed": changed,
        })
        previous = row
    return {**building, "versions": versions}
