"""The database counts must equal counts computed directly from
data/clean_output/brno_area_history_clean.parquet with the rule from ui_design/database.md ("Čas"):
a version is shown in month m when start_month <= m < end_month, where the first version of a
building starts in the month of min(completion_date, valid_from), later versions in the month of
valid_from, and end_month is the month of valid_to (open when there is none).
The months cover the time before the first snapshot, the first snapshot, snapshots dated the 2nd
or 3rd, and the last month."""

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
