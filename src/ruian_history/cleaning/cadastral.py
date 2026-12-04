"""Cadastral areas of a municipality from the ČÚZK RÚIAN shapefiles, and their matching to the districts
(parts) of the municipality, which have no boundaries of their own.
"""

from __future__ import annotations

import os

import geopandas as gpd
import numpy as np
import pandas as pd
import requests

from ..paths import BOUNDARIES_DIR
from ..pipeline.download import USER_AGENT

SHP_URL = "https://services.cuzk.gov.cz/shp/obec/epsg-5514"
CRS_EPSG = 5514
# smallest share of objects a district and a cadastral area must have in common to count as the same place
MIN_SHARE = 0.95


def load_cadastral_areas(municipality_code: str) -> gpd.GeoDataFrame:
    """Cadastral areas (`area_code`, polygon) of one municipality; its archive is downloaded only if not already stored."""
    path = BOUNDARIES_DIR / f"{municipality_code}.zip"
    if not path.exists():
        url = f"{SHP_URL}/{municipality_code}.zip"
        print(f"Downloading: {url}")
        response = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=120)
        response.raise_for_status()
        path.parent.mkdir(parents=True, exist_ok=True)
        tmp = path.with_suffix(".zip.tmp")
        tmp.write_bytes(response.content)
        os.replace(tmp, path)
    areas = gpd.read_file(f"zip://{path.as_posix()}!{municipality_code}/KATUZE_P.shp")
    areas = areas.set_crs(CRS_EPSG, allow_override=True)
    return areas.rename(columns={"KOD": "area_code"})[["area_code", "geometry"]]


def _points_in_areas(points: np.ndarray, areas: gpd.GeoDataFrame) -> pd.Series:
    """Area code per point position; points outside every area are left out."""
    frame = gpd.GeoDataFrame(geometry=points, crs=areas.crs)
    joined = gpd.sjoin(frame, areas, predicate="within")
    return joined.loc[~joined.index.duplicated(), "area_code"]


def match_areas_to_districts(
    points: np.ndarray, districts: np.ndarray, areas: gpd.GeoDataFrame
) -> dict | None:
    """`{area_code: district_code}` derived from objects with a known district, or `None` unless areas and districts match one to one."""
    found = _points_in_areas(points, areas)
    counts = pd.crosstab(found.to_numpy(), districts[found.index])
    if not len(areas) == len(counts.index) == len(counts.columns) == len(set(districts)):
        return None
    dominant = counts.idxmax(axis=1)
    area_share = counts.max(axis=1) / counts.sum(axis=1)
    district_share = counts.max(axis=0) / counts.sum(axis=0)
    if dominant.nunique() != len(dominant) or min(area_share.min(), district_share.min()) < MIN_SHARE:
        return None
    return dominant.to_dict()


def districts_of_points(points: np.ndarray, mapping: dict, areas: gpd.GeoDataFrame) -> pd.Series:
    """District code per point position, for the points inside some cadastral area."""
    return _points_in_areas(points, areas).map(mapping)
