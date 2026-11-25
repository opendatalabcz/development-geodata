"""Data logic of the UI prototype, following the scenarios in ui_design/user_scenarios.md."""

import os
from importlib.resources import files
from pathlib import Path

import geopandas as gpd
import numpy as np
import pandas as pd

# the notebook runs in its own folder, so the default is data/ in the repository root
DATA_DIR = Path(os.environ.get("RUIAN_DATA_DIR") or Path(__file__).resolve().parents[2] / "data")
DATA_FILE = DATA_DIR / "clean_output" / "brno_area_history_clean.parquet"
FIRST_SNAPSHOT = pd.Timestamp("2015-09-01")

# attribute -> (Czech label, codelist file)
CATEGORICAL = {
    "usage_type_code": ("Způsob využití", "CE_ZPUSOB_VYUZITI_OBJEKTU"),
    "building_type_code": ("Typ stavebního objektu", "CS_TYP_STAVEBNIHO_OBJEKTU"),
    "construction_type_code": ("Druh konstrukce", "CE_DRUH_KONSTRUKCE"),
    "elevator_code": ("Výtah", "CE_VYBAVENI_VYTAHEM"),
    "heating_type_code": ("Způsob vytápění", "CE_ZPUSOB_VYTAPENI"),
    "water_connection_code": ("Vodovod", "CE_PRIPOJENI_VODY"),
    "sewage_connection_code": ("Kanalizace", "CE_PRIPOJENI_KANAL"),
    "gas_connection_code": ("Plyn", "CE_PRIPOJENI_PLYNU"),
}
# attribute -> (Czech label, lower bounds of the classes, class names)
NUMERIC = {
    "floor_count": ("Počet podlaží", [0, 2, 3, 5, 10], ["0–1", "2", "3–4", "5–9", "10+"]),
    "unit_count": ("Počet bytů", [0, 1, 2, 3, 11], ["0", "1", "2", "3–10", "11+"]),
    "built_up_area": ("Zastavěná plocha (m²)", [0, 50, 100, 200, 500], ["< 50", "50–99", "100–199", "200–499", "500+"]),
    "completion_year": ("Rok dokončení", [0, 1945, 1970, 1990, 2010], ["před 1945", "1945–69", "1970–89", "1990–2009", "2010+"]),
}
LABELS = {**{k: v[0] for k, v in CATEGORICAL.items()}, **{k: v[0] for k, v in NUMERIC.items()}}

SEQUENTIAL = ["#c6dbef", "#9ecae1", "#6baed6", "#3182bd", "#08519c"]
DISTINCT = ["#4e79a7", "#f28e2b", "#59a14f", "#e15759", "#b07aa1", "#edc948", "#76b7b2", "#ff9da7"]
OTHER, OTHER_COLOR = "ostatní", "#7f6a58"
UNKNOWN, UNKNOWN_COLOR = "nevyplněno", "#c4c9cf"


def codelist(name):
    path = files("ruian_history.cleaning") / "codelists" / f"{name}.csv"
    table = pd.read_csv(path, sep=";", encoding="cp1250", dtype=str)
    return dict(zip(table["KOD"], table["NAZEV"]))


CODELISTS = {attr: codelist(name) for attr, (_, name) in CATEGORICAL.items()}


def load(municipality):
    """All versions of one municipality, with the date from which each version is shown (`start`)."""
    df = gpd.read_parquet(DATA_FILE, filters=[("municipality_name", "==", municipality)])
    if df.empty:
        raise ValueError(f"No data for municipality {municipality!r}")
    for column in ["valid_from", "valid_to", "completion_date"]:
        df[column] = pd.to_datetime(df[column].astype(object))
    df = df.sort_values(["code", "valid_from"]).reset_index(drop=True)
    df["completion_year"] = df["completion_date"].dt.year.astype("Int32")

    # only the first version reaches back to the oldest completion date of the building
    first = ~df.duplicated("code")
    completed = df.groupby("code")["completion_date"].transform("min")
    earlier = first & (completed < df["valid_from"])
    df["start"] = df["valid_from"].mask(earlier, completed)
    return df


def timeline(df):
    """Slider positions: ends of years before the first snapshot, then months."""
    years = [pd.Timestamp(year, 12, 31) for year in range(df["start"].min().year, FIRST_SNAPSHOT.year)]
    months = list(pd.date_range(FIRST_SNAPSHOT, df["valid_from"].max(), freq="MS"))
    return [(str(d.year), d) for d in years] + [(d.strftime("%m/%Y"), d) for d in months]


def valid_at(df, date):
    return ((df["start"] <= date) & (df["valid_to"].isna() | (date < df["valid_to"]))).to_numpy()


def removed_by(df, date):
    """Last versions of buildings that had been removed by `date` and are not valid again."""
    gone = (df["end_reason"] == "removed") & (df["valid_to"] <= date) & ~df["code"].isin(df.loc[valid_at(df, date), "code"])
    return (gone & ~df["code"].where(gone).duplicated(keep="last")).to_numpy()


def classes(df, attr):
    """Class name of every row and the ordered {class name: colour} legend, stable over time."""
    if attr in NUMERIC:
        _, bounds, names = NUMERIC[attr]
        values = df[attr].astype("Float64").to_numpy(dtype=float, na_value=np.nan)
        index = np.searchsorted(bounds, values, side="right") - 1
        result = pd.Series(np.array(names)[index.clip(0)], index=df.index).where(~np.isnan(values), UNKNOWN)
        legend = dict(zip(names, SEQUENTIAL))
    else:
        named = df[attr].map(CODELISTS[attr])
        top = list(named.value_counts().head(len(DISTINCT)).index)
        result = named.where(named.isin(top) | named.isna(), OTHER).fillna(UNKNOWN)
        legend = dict(zip(top, DISTINCT))
        if (result == OTHER).any():
            legend[OTHER] = OTHER_COLOR
    legend[UNKNOWN] = UNKNOWN_COLOR
    return result, legend


def apply_filters(df, filters):
    """`filters` is {attr: set of codes} or {attr: (low, high)}; AND between attributes, OR within one.

    Returns the matching rows and the rows that fail only because a filtered value is not filled in.
    """
    matches = np.ones(len(df), bool)
    possible = np.ones(len(df), bool)
    for attr, wanted in filters.items():
        known = df[attr].notna().to_numpy()
        if attr in NUMERIC:
            hit = df[attr].between(*wanted).fillna(False).to_numpy(dtype=bool)
        else:
            hit = df[attr].isin(wanted).to_numpy()
        matches &= hit
        possible &= hit | ~known
    return matches, possible & ~matches


def value_text(attr, value):
    if pd.isna(value):
        return UNKNOWN
    if attr in CATEGORICAL:
        return CODELISTS[attr].get(value, str(value))
    return str(int(value))


def history(df, code):
    """One row per version of a building; a leading ● marks a change against the previous version."""
    versions = df[df["code"] == code]
    rows, previous = [], {}
    for _, version in versions.iterrows():
        current = {attr: value_text(attr, version[attr]) for attr in LABELS}
        row = {
            "Platí od": version["valid_from"].strftime("%m/%Y"),
            "Platí do": "—" if pd.isna(version["valid_to"]) else version["valid_to"].strftime("%m/%Y"),
        }
        for attr, text in current.items():
            changed = attr in previous and previous[attr] != text
            row[LABELS[attr]] = f"● {text}" if changed else text
        rows.append(row)
        previous = current
    return pd.DataFrame(rows)
