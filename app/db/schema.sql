-- Draft schema of the application database (PostgreSQL + PostGIS).
-- Rules and reasoning: ui_design/database.md. Runs without errors on PostGIS 17-3.5 (docker-compose.yml); not yet tested with data.

CREATE EXTENSION IF NOT EXISTS postgis;
CREATE EXTENSION IF NOT EXISTS pg_trgm;
CREATE EXTENSION IF NOT EXISTS unaccent;

-- Code lists (usage, construction, ...) from src/ruian_history/cleaning/codelists/.
CREATE TABLE codelist_value (
    attribute text     NOT NULL,   -- column name in building_version, e.g. 'usage_type_code'
    code      smallint NOT NULL,
    name      text     NOT NULL,
    PRIMARY KEY (attribute, code)
);

-- Boundaries of areas come from the ČÚZK RÚIAN shapefiles, simplified for display. They are only
-- used to draw areas and to zoom to them; buildings are assigned to areas by their codes.
CREATE TABLE region (
    code          integer PRIMARY KEY,                       -- VUSC code
    name          text    NOT NULL,
    boundary_3857 geometry(MultiPolygon, 3857) NOT NULL
);

-- All municipalities of the loaded boundaries, including those without building data.
CREATE TABLE municipality (
    code          integer PRIMARY KEY,
    name          text    NOT NULL,
    region_code   integer REFERENCES region,                 -- NULL until boundaries are imported
    boundary_3857 geometry(MultiPolygon, 3857)
);

-- Parts of municipalities. The source data only has the code; names come from codelists/UI_CAST_OBCE.csv.
CREATE TABLE district (
    code              integer PRIMARY KEY,
    municipality_code integer NOT NULL REFERENCES municipality,
    name              text,
    boundary_3857     geometry(MultiPolygon, 3857)           -- NULL if no matching polygon is known
);

CREATE TABLE building (
    code              bigint  PRIMARY KEY,
    municipality_code integer NOT NULL REFERENCES municipality
);

-- One row per version of a building (SCD2 output of the pipeline, after cleaning).
CREATE TABLE building_version (
    id                bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code              bigint  NOT NULL REFERENCES building,
    municipality_code integer NOT NULL REFERENCES municipality,   -- copy of building.municipality_code
    district_code     integer REFERENCES district,
    district_inferred boolean NOT NULL DEFAULT false,            -- filled by the cleaning, not recorded in RÚIAN

    -- validity as recorded in the registry snapshots
    valid_from        date NOT NULL,
    valid_to          date,                                       -- NULL = valid in the last snapshot
    end_reason        text CHECK (end_reason IN ('change', 'removed')),
    CHECK ((valid_to IS NULL) = (end_reason IS NULL)),
    CHECK (valid_to IS NULL OR valid_to > valid_from),

    -- validity as shown on the map, in whole months: year * 12 + month - 1.
    -- The version is shown in month m when start_month <= m and (end_month IS NULL or m < end_month).
    -- start_month is filled by the import, because the first version reaches back to completion_date.
    start_month       integer NOT NULL,
    end_month         integer GENERATED ALWAYS AS
        (EXTRACT(YEAR FROM valid_to)::integer * 12 + EXTRACT(MONTH FROM valid_to)::integer - 1) STORED,
    CHECK (end_month IS NULL OR end_month > start_month),
    -- first version without completion_date: the real start is unknown, so before start_month
    -- it is only shown when the user asks for it
    start_unknown     boolean NOT NULL DEFAULT false,
    -- attributes shown in the building detail, and 'geometry', that differ from the previous version;
    -- NULL for the first version, empty when nothing shown changed. Filled by the import.
    changed           text[],

    completion_date        date,
    building_type_code     smallint,
    usage_type_code        smallint,
    construction_type_code smallint,
    sewage_connection_code smallint,
    gas_connection_code    smallint,
    water_connection_code  smallint,
    elevator_code          smallint,
    heating_type_code      smallint,
    unit_count             integer,
    floor_count            integer,
    built_up_area          double precision,

    house_numbers     text[],
    parcel_ids        text[],
    iskn_building_id  text,

    -- polygon if the registry has one, otherwise the definition point, otherwise NULL
    geom_kind         text CHECK (geom_kind IN ('polygon', 'point')),
    geom_3857         geometry(Geometry, 3857),                   -- for map tiles
    location_5514     geometry(Point, 5514),                      -- centroid or definition point, for metric grids
    CHECK ((geom_kind IS NULL) = (geom_3857 IS NULL)),

    UNIQUE (code, valid_from)
);

-- at most one open version per building
CREATE UNIQUE INDEX building_version_open ON building_version (code) WHERE valid_to IS NULL;
CREATE INDEX building_version_geom ON building_version USING gist (geom_3857) WHERE geom_3857 IS NOT NULL;
CREATE INDEX building_version_location ON building_version USING gist (location_5514) WHERE location_5514 IS NOT NULL;
-- counts and statistics "valid in month m" within an area
CREATE INDEX building_version_area_time ON building_version (municipality_code, start_month, end_month);
CREATE INDEX building_version_district_time ON building_version (district_code, start_month, end_month);

-- one row: which data is loaded
CREATE TABLE dataset_info (
    singleton       boolean PRIMARY KEY DEFAULT true CHECK (singleton),
    first_snapshot  date NOT NULL,
    last_snapshot   date NOT NULL,
    imported_at     timestamptz NOT NULL DEFAULT now()
);
