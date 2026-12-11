"""Search of areas (municipalities and their parts) and of buildings by house number or code.

Text is compared without case and diacritics, so "kralovo" finds Královo Pole.
"""

import re
import unicodedata
from collections import Counter
from datetime import datetime

import psycopg
from psycopg.rows import dict_row

MAX_AREAS = 6
MAX_BUILDINGS = 8
# building codes are longer than any house number
MIN_CODE_DIGITS = 6

EXTENT = """
SELECT {column} AS code, ST_XMin(b) AS west, ST_YMin(b) AS south, ST_XMax(b) AS east, ST_YMax(b) AS north
FROM (SELECT {column}, ST_Transform(ST_SetSRID(ST_Extent(geom_3857)::geometry, 3857), 4326) AS b
      FROM building_version WHERE {column} IS NOT NULL GROUP BY 1) e
"""

# the newest version of each building
BUILDINGS = """
SELECT DISTINCT ON (v.code) v.code, v.house_numbers, v.valid_to IS NOT NULL AS removed,
       t.name AS building_type, m.name AS municipality, d.name AS district,
       ST_X(p) AS lng, ST_Y(p) AS lat
FROM building_version v
JOIN municipality m ON m.code = v.municipality_code
LEFT JOIN district d ON d.code = v.district_code
LEFT JOIN codelist_value t ON t.attribute = 'building_type_code' AND t.code = v.building_type_code
LEFT JOIN LATERAL ST_Transform(ST_PointOnSurface(v.geom_3857), 4326) p ON true
WHERE {condition}
ORDER BY v.code, v.valid_from DESC
"""


def fold(text: str) -> str:
    decomposed = unicodedata.normalize("NFKD", text.lower())
    return "".join(c for c in decomposed if not unicodedata.combining(c))


_areas: dict[datetime, list[dict]] = {}


def areas(conn: psycopg.Connection) -> list[dict]:
    """Areas with buildings and the extent of their buildings in degrees [west, south, east, north].
    Parts are only listed in municipalities with more than one. Kept until the next import."""
    imported_at = conn.execute("SELECT imported_at FROM dataset_info").fetchone()[0]
    if imported_at in _areas:
        return _areas[imported_at]
    with conn.cursor(row_factory=dict_row) as cur:
        municipalities = cur.execute(
            f"SELECT e.*, m.name FROM ({EXTENT.format(column='municipality_code')}) e JOIN municipality m USING (code)"
        ).fetchall()
        districts = cur.execute(
            f"""SELECT e.*, d.name, d.municipality_code, m.name AS municipality
                FROM ({EXTENT.format(column='district_code')}) e JOIN district d USING (code)
                JOIN municipality m ON m.code = d.municipality_code"""
        ).fetchall()
    parts = Counter(d["municipality_code"] for d in districts)
    found = [{"kind": "municipality", "municipality": None, **m} for m in municipalities] + [
        {"kind": "district", **d} for d in districts if parts[d["municipality_code"]] > 1
    ]
    _areas.clear()
    _areas[imported_at] = [
        {"kind": a["kind"], "code": a["code"], "name": a["name"], "municipality": a["municipality"],
         "bbox": [a["west"], a["south"], a["east"], a["north"]]}
        for a in found
    ]
    return _areas[imported_at]


def find_area(conn: psycopg.Connection, kind: str, code: int) -> dict | None:
    return next((a for a in areas(conn) if a["kind"] == kind and a["code"] == code), None)


def matching_areas(conn: psycopg.Connection, text: str) -> list[dict]:
    """Areas whose name starts with `text`, then those with a word starting with it."""
    wanted = fold(text).strip()
    if not wanted:
        return []
    ranked = []
    for area in areas(conn):
        name = fold(area["name"])
        if name.startswith(wanted):
            rank = 0
        elif any(word.startswith(wanted) for word in re.split(r"[\s\-]+", name)):
            rank = 1
        else:
            continue
        ranked.append((rank, area["kind"] != "municipality", fold(area["name"]), area))
    return [area for *_, area in sorted(ranked, key=lambda r: r[:3])]


def building_label(row: dict) -> str:
    place = row["municipality"] if not row["district"] or row["district"] == row["municipality"] else (
        f"{row['municipality']} – {row['district']}"
    )
    if not row["house_numbers"]:
        return f"Budova bez čísla, {place}"
    prefix = "č. ev." if "evidenčním" in (row["building_type"] or "") else "č. p."
    return f"{prefix} {', '.join(sorted(row['house_numbers']))}, {place}"


def search(conn: psycopg.Connection, query: str) -> dict:
    """Areas matching the words of `query`, and buildings with its number: a house number, or a
    building code. With a house number, the words narrow the buildings to the areas they name."""
    numbers = re.findall(r"\d+", query)
    # "č. p." and "č. ev." are not names of places
    words = re.sub(r"\d+|\bc\.?\s*(p|ev)\.?(\s|$)|\bcp\b|\bcev\b", " ", fold(query)).strip(" ,.-")
    found_areas = matching_areas(conn, words)
    buildings = []
    if numbers:
        params: dict = {}
        number = numbers[0]
        if len(number) >= MIN_CODE_DIGITS:
            condition = "v.code = %(code)s"
            params["code"] = int(number)
        else:
            condition = "%(number)s = ANY(v.house_numbers)"
            params["number"] = number
            if words:
                if not found_areas:
                    return {"areas": [], "buildings": []}
                params["municipalities"] = [a["code"] for a in found_areas if a["kind"] == "municipality"]
                params["districts"] = [a["code"] for a in found_areas if a["kind"] == "district"]
                condition += """ AND (v.municipality_code = ANY(%(municipalities)s::integer[])
                                      OR v.district_code = ANY(%(districts)s::integer[]))"""
        with conn.cursor(row_factory=dict_row) as cur:
            rows = cur.execute(
                f"SELECT * FROM ({BUILDINGS.format(condition=condition)}) b ORDER BY removed, municipality, district "
                f"LIMIT {MAX_BUILDINGS}",
                params,
            ).fetchall()
        buildings = [
            {"code": r["code"], "label": building_label(r), "removed": r["removed"],
             "center": [r["lng"], r["lat"]] if r["lng"] is not None else None}
            for r in rows
        ]
        # with a number the areas only narrow the buildings
        found_areas = []
    return {"areas": found_areas[:MAX_AREAS], "buildings": buildings}
