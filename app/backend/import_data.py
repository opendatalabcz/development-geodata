"""Load cleaned history Parquet files into the application database.

Usage: python app/backend/import_data.py [--if-empty] [parquet file ...]
Default file: data/clean_output/brno_area_history_clean.parquet. The import replaces all data in
the database; with --if-empty it does nothing when data is already loaded. Connection: $DATABASE_URL, default postgresql://ruian:ruian@127.0.0.1:5433/ruian.
"""

import os
import sys
import time
from pathlib import Path

import pandas as pd
import psycopg

from building_detail import ATTRIBUTES
from month_counts import to_month

ROOT = Path(__file__).resolve().parents[2]
CODELIST_DIR = ROOT / "src" / "ruian_history" / "cleaning" / "codelists"
DEFAULT_FILES = [ROOT / "data" / "clean_output" / "brno_area_history_clean.parquet"]
DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://ruian:ruian@127.0.0.1:5433/ruian")

# building_version column -> code list file with the names of its values
CODELISTS = {
    "building_type_code": "CS_TYP_STAVEBNIHO_OBJEKTU",
    "usage_type_code": "CE_ZPUSOB_VYUZITI_OBJEKTU",
    "construction_type_code": "CE_DRUH_KONSTRUKCE",
    "sewage_connection_code": "CE_PRIPOJENI_KANAL",
    "gas_connection_code": "CE_PRIPOJENI_PLYNU",
    "water_connection_code": "CE_PRIPOJENI_VODY",
    "elevator_code": "CE_VYBAVENI_VYTAHEM",
    "heating_type_code": "CE_ZPUSOB_VYTAPENI",
}

# Parquet columns copied as they are into the staging table (name -> SQL type)
STAGING_COLUMNS = {
    "code": "bigint",
    "municipality_code": "integer",
    "district_code": "integer",
    "district_inferred": "boolean",
    "valid_from": "date",
    "valid_to": "date",
    "end_reason": "text",
    "completion_date": "date",
    "building_type_code": "smallint",
    "usage_type_code": "smallint",
    "construction_type_code": "smallint",
    "sewage_connection_code": "smallint",
    "gas_connection_code": "smallint",
    "water_connection_code": "smallint",
    "elevator_code": "smallint",
    "heating_type_code": "smallint",
    "unit_count": "integer",
    "floor_count": "integer",
    "built_up_area": "double precision",
    "house_numbers": "text[]",
    "parcel_ids": "text[]",
    "iskn_building_id": "text",
    # WKB in EPSG:5514, as hex text (PostGIS reads it directly)
    "geometry": "geometry",
    "reference_point": "geometry",
}
BINARY_COLUMNS = ("geometry", "reference_point")
ARRAY_COLUMNS = ("house_numbers", "parcel_ids")


def read_parquet(files: list[Path]) -> pd.DataFrame:
    df = pd.concat(
        [pd.read_parquet(f, columns=[*STAGING_COLUMNS, "municipality_name"]) for f in files],
        ignore_index=True,
    )
    for col in BINARY_COLUMNS:
        df[col] = df[col].map(lambda b: b.hex() if isinstance(b, bytes) else None)
    for col in ARRAY_COLUMNS:
        df[col] = df[col].map(lambda a: [str(x) for x in a] if a is not None else None)
    return df


def clean_value(value):
    """Missing values (NaN, NA, NaT) become None; everything else stays."""
    if isinstance(value, list):
        return value
    return None if pd.isna(value) else value


def load_codelists(cur: psycopg.Cursor) -> None:
    for attribute, file in CODELISTS.items():
        codelist = pd.read_csv(CODELIST_DIR / f"{file}.csv", sep=";", encoding="cp1250", dtype=str)
        with cur.copy("COPY codelist_value (attribute, code, name) FROM STDIN") as copy:
            for code, name in zip(codelist["KOD"], codelist["NAZEV"]):
                copy.write_row((attribute, int(code), name))


def load_municipalities_and_districts(cur: psycopg.Cursor, df: pd.DataFrame) -> None:
    municipalities = df[["municipality_code", "municipality_name"]].drop_duplicates("municipality_code")
    with cur.copy("COPY municipality (code, name) FROM STDIN") as copy:
        for code, name in municipalities.itertuples(index=False):
            copy.write_row((int(code), name))

    parts = pd.read_csv(CODELIST_DIR / "UI_CAST_OBCE.csv", sep=";", encoding="cp1250", dtype=str)
    used = set(df["district_code"].dropna())
    parts = parts[parts["KOD"].isin(used)]
    with cur.copy("COPY district (code, municipality_code, name) FROM STDIN") as copy:
        for code, name, municipality_code in zip(parts["KOD"], parts["NAZEV"], parts["OBEC_KOD"]):
            copy.write_row((int(code), int(municipality_code), name))


def load_buildings_and_versions(cur: psycopg.Cursor, df: pd.DataFrame) -> None:
    columns = ", ".join(f"{name} {sql_type}" for name, sql_type in STAGING_COLUMNS.items())
    cur.execute(f"CREATE TEMP TABLE staging ({columns}) ON COMMIT DROP")
    names = list(STAGING_COLUMNS)
    with cur.copy(f"COPY staging ({', '.join(names)}) FROM STDIN") as copy:
        for row in df[names].itertuples(index=False):
            copy.write_row([clean_value(v) for v in row])

    cur.execute(
        """INSERT INTO building (code, municipality_code)
           SELECT DISTINCT code, municipality_code FROM staging"""
    )
    # rn = 1 is the first version of a building: it starts at the earlier of its completion
    # date and valid_from. Other versions start at valid_from. See ui_design/database.md, "Čas".
    cur.execute(
        f"""INSERT INTO building_version (
                code, municipality_code, district_code, district_inferred,
                valid_from, valid_to, end_reason, start_month, start_unknown,
                completion_date, building_type_code, usage_type_code, construction_type_code,
                sewage_connection_code, gas_connection_code, water_connection_code,
                elevator_code, heating_type_code, unit_count, floor_count, built_up_area,
                house_numbers, parcel_ids, iskn_building_id,
                geom_kind, geom_3857, location_5514)
            SELECT
                code, municipality_code, district_code, district_inferred,
                valid_from, valid_to, end_reason,
                CASE WHEN rn = 1 THEN {to_month("LEAST(completion_date, valid_from)")}
                     ELSE {to_month("valid_from")} END,
                rn = 1 AND completion_date IS NULL,
                completion_date, building_type_code, usage_type_code, construction_type_code,
                sewage_connection_code, gas_connection_code, water_connection_code,
                elevator_code, heating_type_code, unit_count, floor_count, built_up_area,
                house_numbers, parcel_ids, iskn_building_id,
                CASE WHEN geometry IS NOT NULL THEN 'polygon'
                     WHEN reference_point IS NOT NULL THEN 'point' END,
                ST_Transform(ST_SetSRID(COALESCE(geometry, reference_point), 5514), 3857),
                ST_SetSRID(CASE WHEN geometry IS NOT NULL THEN ST_Centroid(geometry)
                                ELSE reference_point END, 5514)
            FROM (SELECT *, row_number() OVER (PARTITION BY code ORDER BY valid_from) AS rn
                  FROM staging) s"""
    )


def sorted_array(column: str) -> str:
    """SQL for the sorted values of an array column; an empty array becomes NULL, as in the detail."""
    return f"(SELECT array_agg(x ORDER BY x) FROM unnest({column}) x)"


def fill_changed(cur: psycopg.Cursor) -> None:
    """For every version but the first, the shown attributes and the geometry that differ from the
    previous version."""
    compared = [(a, sorted_array(a) if a in ARRAY_COLUMNS else a) for a in ATTRIBUTES]
    compared.append(("geometry", "ST_AsBinary(geom_3857)"))
    differences = ",\n".join(
        f"CASE WHEN {sql} IS DISTINCT FROM lag({sql}) OVER versions THEN '{name}' END" for name, sql in compared
    )
    cur.execute(
        f"""UPDATE building_version bv SET changed = c.changed
            FROM (SELECT id,
                         CASE WHEN row_number() OVER versions > 1
                              THEN array_remove(ARRAY[{differences}], NULL) END AS changed
                  FROM building_version
                  WINDOW versions AS (PARTITION BY code ORDER BY valid_from)) c
            WHERE bv.id = c.id AND c.changed IS NOT NULL"""
    )


def has_data() -> bool:
    with psycopg.connect(DATABASE_URL) as conn:
        return conn.execute("SELECT EXISTS (SELECT FROM dataset_info)").fetchone()[0]


def main() -> None:
    args = sys.argv[1:]
    if "--if-empty" in args:
        args.remove("--if-empty")
        if has_data():
            print("data is already loaded, skipping the import")
            return
    files = [Path(p) for p in args] or DEFAULT_FILES
    started = time.time()
    df = read_parquet(files)
    print(f"read {len(df)} rows from {len(files)} file(s) in {time.time() - started:.1f} s")

    with psycopg.connect(DATABASE_URL) as conn, conn.cursor() as cur:
        cur.execute(
            "TRUNCATE dataset_info, building_version, building, district, municipality, region, "
            "codelist_value RESTART IDENTITY"
        )
        load_codelists(cur)
        load_municipalities_and_districts(cur, df)
        load_buildings_and_versions(cur, df)
        fill_changed(cur)
        cur.execute(
            "INSERT INTO dataset_info (first_snapshot, last_snapshot) "
            "SELECT min(valid_from), max(valid_from) FROM building_version"
        )
    print(f"import finished in {time.time() - started:.1f} s")


if __name__ == "__main__":
    main()
