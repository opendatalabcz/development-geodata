"""FastAPI backend: map tiles of building versions."""

import os
from contextlib import asynccontextmanager

from fastapi import FastAPI, HTTPException, Response
from psycopg_pool import ConnectionPool

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://ruian:ruian@127.0.0.1:5433/ruian")
TILE_EXTENT = 4096
TILE_BUFFER = 64   # pixels around the tile, so outlines are not cut at the edge

# Every version of every building in the tile is sent. The browser decides what is shown in the
# chosen month from start_month and end_month (end_month is missing for an open version).
TILE_QUERY = f"""
WITH env AS (SELECT ST_TileEnvelope(%(z)s, %(x)s, %(y)s) AS box)
SELECT ST_AsMVT(tile, 'buildings', {TILE_EXTENT}, 'geom', 'id')
FROM (
    SELECT
        bv.id,
        bv.start_month,
        bv.end_month,
        bv.start_unknown,
        bv.geom_kind,
        bv.building_type_code,
        bv.usage_type_code,
        bv.floor_count,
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


@app.get("/api/tiles/{z}/{x}/{y}.mvt")
def tile(z: int, x: int, y: int) -> Response:
    if not (0 <= z <= 22 and 0 <= x < 2**z and 0 <= y < 2**z):
        raise HTTPException(status_code=404, detail="tile outside the tile grid")
    with pool.connection() as conn:
        content = conn.execute(TILE_QUERY, {"z": z, "x": x, "y": y}).fetchone()[0]
    if not content:
        return Response(status_code=204)
    return Response(content=bytes(content), media_type="application/vnd.mapbox-vector-tile")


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
