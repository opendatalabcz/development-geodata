"""The database counts must equal what the UI prototype (ui_design/prototype/prototype_data.py)
shows at the last day of the month. Expected values were taken from the prototype; they cover the
months before the first snapshot, the first snapshot, and snapshots dated the 2nd or 3rd."""

import os

import psycopg
import pytest

from month_counts import count_valid, month_number

DATABASE_URL = os.environ.get("DATABASE_URL", "postgresql://ruian:ruian@127.0.0.1:5433/ruian")

MONTHS = [(2005, 12), (2015, 8), (2015, 9), (2018, 12), (2021, 3), (2021, 6), (2026, 8)]
EXPECTED = {  # municipality code -> counts in MONTHS
    582786: [35920, 40959, 90719, 81612, 80962, 81036, 74078],  # Brno
    583251: [1311, 1777, 3513, 3572, 3566, 3574, 3668],         # Kuřim
}


@pytest.fixture(scope="module")
def conn():
    with psycopg.connect(DATABASE_URL) as connection:
        yield connection


@pytest.mark.parametrize("municipality_code", EXPECTED)
def test_counts_match_prototype(conn, municipality_code):
    actual = [count_valid(conn, month_number(y, m), municipality_code) for y, m in MONTHS]
    assert actual == EXPECTED[municipality_code]
