"""Counts of buildings valid in a month (the numbers shown next to the map legend)."""

import psycopg


def month_number(year: int, month: int) -> int:
    """Month number used in the database: year * 12 + month - 1 (January = 0)."""
    return year * 12 + month - 1


def to_month(expr: str) -> str:
    """SQL for the month number of a date: year * 12 + month - 1."""
    return f"(EXTRACT(YEAR FROM {expr})::integer * 12 + EXTRACT(MONTH FROM {expr})::integer - 1)"


def count_valid(conn: psycopg.Connection, month: int, municipality_code: int) -> int:
    """Versions shown in `month` in one municipality; a building has at most one per month."""
    return conn.execute(
        """SELECT count(*) FROM building_version
           WHERE municipality_code = %s AND start_month <= %s AND (end_month IS NULL OR %s < end_month)""",
        (municipality_code, month, month),
    ).fetchone()[0]
