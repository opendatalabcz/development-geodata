"""FastAPI backend: map tiles of building versions, their colouring, and building detail."""

import gzip
import hashlib
import os
from contextlib import asynccontextmanager
from datetime import datetime
from functools import lru_cache

from fastapi import FastAPI, HTTPException, Request, Response
from psycopg_pool import ConnectionPool

from building_detail import building_detail
from changes import CLASSES, change_list, timeline
from coloring import LABELS, NUMERIC, SQL_VALUES, class_counts, map_classes
from filters import FilterError, filter_options, parse_filters, state_sql
from month_counts import to_month
from search import find_area, search
from stats import construction, distributions, relation, summary

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://ruian:ruian@127.0.0.1:5433/ruian")
TILE_EXTENT = 4096
TILE_BUFFER = 64   # pixels around the tile, so outlines are not cut at the edge
TILE_CACHE_SIZE = 4096  # gzipped tiles in memory; Brno and its surroundings have about 2,700 (20 MB)

# Every version of every building in the tile is sent. The browser decides what is shown in the
# chosen month from start_month and end_month (end_month is missing for an open version); `removed`
# marks the last version of a removed building, which can be shown after its end
# (it is null, so left out, for open versions); `registered` and `last_change` date the changes of
# the building for the map of changes.
TILE_ATTRIBUTES = ",\n        ".join(f"{sql} AS {name}" for name, sql in SQL_VALUES.items())
TILE_QUERY = f"""
WITH env AS (SELECT ST_TileEnvelope(%(z)s, %(x)s, %(y)s) AS box)
SELECT ST_AsMVT(tile, 'buildings', {TILE_EXTENT}, 'geom', 'id')
FROM (
    SELECT
        bv.id,
        bv.code,
        bv.start_month,
        bv.end_month,
        bv.start_unknown,
        bv.end_reason = 'removed' AS removed,
        -- for the map of changes: the month the building entered the registry, and the month of the
        -- latest change of shown attributes or geometry up to this version (missing without one)
        (SELECT {to_month("min(p.valid_from)")} FROM building_version p WHERE p.code = bv.code) AS registered,
        (SELECT max(p.start_month) FROM building_version p
         WHERE p.code = bv.code AND p.valid_from <= bv.valid_from AND p.changed <> '{{}}') AS last_change,
        bv.geom_kind,
        {TILE_ATTRIBUTES},
        ST_AsMVTGeom(bv.geom_3857, env.box, {TILE_EXTENT}, {TILE_BUFFER}, true) AS geom
    FROM building_version bv, env
    WHERE bv.geom_3857 && env.box
) tile
WHERE tile.geom IS NOT NULL
"""

pool = ConnectionPool(DATABASE_URL, open=False)


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool.open()
    yield
    pool.close()


app = FastAPI(title="RUIAN history", lifespan=lifespan)


@lru_cache(maxsize=TILE_CACHE_SIZE)
def render_tile(z: int, x: int, y: int, imported_at: datetime) -> tuple[bytes, str]:
    """Gzipped tile and its ETag; the tile is b"" if it has no buildings. `imported_at` is only part of the cache key,
    so tiles of a previous import are not served after the data is replaced."""
    with pool.connection() as conn:
        content = conn.execute(TILE_QUERY, {"z": z, "x": x, "y": y}).fetchone()[0]
    if not content:
        return b"", ""
    compressed = gzip.compress(bytes(content), compresslevel=6, mtime=0)
    return compressed, f'W/"{hashlib.blake2b(compressed, digest_size=16).hexdigest()}"'


@app.get("/api/tiles/{z}/{x}/{y}.mvt")
def tile(z: int, x: int, y: int, request: Request) -> Response:
    if not (0 <= z <= 22 and 0 <= x < 2**z and 0 <= y < 2**z):
        raise HTTPException(status_code=404, detail="tile outside the tile grid")
    with pool.connection() as conn:
        row = conn.execute("SELECT imported_at FROM dataset_info").fetchone()
    content, etag = render_tile(z, x, y, row[0]) if row else (b"", "")
    if not content:
        return Response(status_code=204)
    # the browser keeps the tile, but asks every time whether it is still current
    headers = {"Vary": "Accept-Encoding", "Cache-Control": "no-cache", "ETag": etag}
    if etag in request.headers.get("if-none-match", ""):
        return Response(status_code=304, headers=headers)
    if "gzip" in request.headers.get("accept-encoding", ""):
        headers["Content-Encoding"] = "gzip"
    else:
        content = gzip.decompress(content)
    return Response(content=content, media_type="application/vnd.mapbox-vector-tile", headers=headers)


@app.get("/api/dataset")
def dataset() -> dict:
    """Range of the time slider: first month shown on the map and the first and last snapshot months."""
    with pool.connection() as conn:
        first_month, first_snapshot, last_snapshot = conn.execute(
            """SELECT (SELECT min(start_month) FROM building_version),
                      first_snapshot, last_snapshot FROM dataset_info"""
        ).fetchone()
    month = lambda d: d.year * 12 + d.month - 1
    return {
        "first_month": first_month,
        "first_snapshot_month": month(first_snapshot),
        "last_snapshot_month": month(last_snapshot),
    }


@app.get("/api/buildings/{code}")
def building(code: int) -> dict:
    with pool.connection() as conn:
        detail = building_detail(conn, code)
    if detail is None:
        raise HTTPException(status_code=404, detail="unknown building")
    return detail


@app.get("/api/attributes")
def attributes() -> list[dict]:
    """Attributes the map can be coloured and filtered by."""
    return [{"name": name, "label": label, "numeric": name in NUMERIC} for name, label in LABELS.items()]


def check_attribute(attribute: str) -> None:
    if attribute not in LABELS:
        raise HTTPException(status_code=404, detail="unknown attribute")


@app.get("/api/map/classes")
def classes(attribute: str) -> dict:
    check_attribute(attribute)
    with pool.connection() as conn:
        return map_classes(conn, attribute)


@app.get("/api/map/counts")
def counts(
    month: int,
    west: float,
    south: float,
    east: float,
    north: float,
    attribute: str | None = None,
    filters: str | None = None,
    area: str | None = None,
) -> dict:
    # a zoomed out map can reach beyond the edges of the world, which cannot be projected
    bbox = (max(west, -179.9), max(south, -85.0), min(east, 179.9), min(north, 85.0))
    if attribute is not None:
        check_attribute(attribute)
    try:
        parsed = parse_filters(filters)
    except FilterError as error:
        raise HTTPException(status_code=422, detail=str(error)) from error
    state_params: dict = {}
    state = state_sql(parsed, state_params)
    with pool.connection() as conn:
        chosen = parse_area(conn, area)
        attribute_classes = map_classes(conn, attribute) if attribute else None
        return class_counts(conn, month, bbox, attribute, attribute_classes, state, state_params, chosen)


@app.get("/api/filters/options")
def options(attribute: str, month: int, area: str | None = None) -> dict:
    """Values a filter of `attribute` offers, with counts of buildings valid in `month`."""
    check_attribute(attribute)
    with pool.connection() as conn:
        return filter_options(conn, attribute, month, parse_area(conn, area))


def parse_area(conn, area: str | None) -> tuple[str, int] | None:
    """An area as the search returns it, written "kind:code", e.g. "municipality:582786"."""
    if area is None:
        return None
    kind, _, code = area.partition(":")
    if not code.isdigit() or find_area(conn, kind, int(code)) is None:
        raise HTTPException(status_code=404, detail="unknown area")
    return kind, int(code)


@app.get("/api/stats/construction")
def stats_construction(month: int, area: str | None = None) -> dict:
    """Buildings valid in `month` in `area` by year and period of completion."""
    with pool.connection() as conn:
        return construction(conn, month, parse_area(conn, area))


@app.get("/api/areas/{kind}/{code}")
def area_endpoint(kind: str, code: int) -> dict:
    """One area as the search returns it, for an area named in the page's address."""
    with pool.connection() as conn:
        found = find_area(conn, kind, code)
    if found is None:
        raise HTTPException(status_code=404, detail="unknown area")
    return found


@app.get("/api/search")
def search_endpoint(q: str) -> dict:
    """Areas and buildings matching the text, for the search bar."""
    with pool.connection() as conn:
        return search(conn, q[:100])


@app.get("/api/stats/summary")
def stats_summary(month: int, area: str | None = None) -> dict:
    """Summary cards of the analysis page: buildings valid in `month` in `area` (all data without one)."""
    with pool.connection() as conn:
        return summary(conn, month, parse_area(conn, area))


@app.get("/api/stats/distributions")
def stats_distributions(month: int, area: str | None = None) -> list[dict]:
    """Distribution of every attribute among buildings valid in `month` in `area`."""
    with pool.connection() as conn:
        return distributions(conn, month, parse_area(conn, area))


@app.get("/api/stats/relation")
def stats_relation(month: int, x: str, y: str, area: str | None = None) -> dict:
    """Buildings valid in `month` in `area` in the classes of two attributes, and how strongly
    the attributes go together."""
    check_attribute(x)
    check_attribute(y)
    if x == y:
        raise HTTPException(status_code=400, detail="the attributes must differ")
    with pool.connection() as conn:
        return relation(conn, month, parse_area(conn, area), x, y)


@app.get("/api/changes/timeline")
def changes_timeline(area: str | None = None) -> dict:
    """New, removed and changed buildings in `area` in every month of the registry's snapshots."""
    with pool.connection() as conn:
        return timeline(conn, parse_area(conn, area))


@app.get("/api/changes/list")
def changes_list(start: int, end: int, area: str | None = None, classes: str | None = None, offset: int = 0) -> dict:
    """Counts of changes in `area` in the months `start` to `end`, and one page of them from the newest;
    `classes` of the map (comma separated, all without it) chooses which are listed."""
    if start > end:
        raise HTTPException(status_code=400, detail="the period ends before it starts")
    chosen = None if classes is None else [c for c in classes.split(",") if c]
    if chosen is not None and not set(chosen) <= set(CLASSES):
        raise HTTPException(status_code=422, detail="unknown class of change")
    with pool.connection() as conn:
        return change_list(conn, start, end, parse_area(conn, area), chosen, max(offset, 0))
