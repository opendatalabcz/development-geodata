"""Counts in the legend must add up, agree with the month counts and with the definition of the classes."""

import pytest

from coloring import LABELS, interval_label
from main import pool
from month_counts import month_number

MONTH = month_number(2019, 3)
EVERYWHERE = {"west": 10, "south": 45, "east": 20, "north": 55}
BRNO_CENTRE = {"west": 16.60, "south": 49.19, "east": 16.62, "north": 49.20}
VALID = "start_month <= %(m)s AND (end_month IS NULL OR %(m)s < end_month)"


def scalar(sql):
    with pool.connection() as conn:
        return conn.execute(sql, {"m": MONTH}).fetchone()[0]


@pytest.mark.parametrize("attribute", LABELS)
def test_class_counts_add_up(client, attribute):
    classes = client.get("/api/map/classes", params={"attribute": attribute}).json()["classes"]
    counts = client.get("/api/map/counts", params={"attribute": attribute, "month": MONTH, **BRNO_CENTRE}).json()
    assert len(counts["classes"]) == len(classes)
    assert sum(c["total"] for c in counts["classes"]) == counts["total"]
    assert sum(c["in_view"] for c in counts["classes"]) == counts["in_view"]
    assert 0 < counts["in_view"] < counts["total"]
    assert counts["total"] == scalar(f"SELECT count(*) FROM building_version WHERE {VALID}")


def test_view_of_everything_misses_only_buildings_without_location(client):
    counts = client.get("/api/map/counts", params={"month": MONTH, **EVERYWHERE}).json()
    assert counts["classes"] is None
    assert counts["without_location"] > 0
    assert counts["in_view"] == counts["total"] - counts["without_location"]


def test_fixed_intervals(client):
    query = {"attribute": "floor_count", "month": MONTH}
    labels = [c["label"] for c in client.get("/api/map/classes", params={"attribute": "floor_count"}).json()["classes"]]
    assert labels == ["0–1", "2", "3", "4", "5–6", "7–9", "10+", "nevyplněno"]
    counts = client.get("/api/map/counts", params={**query, **EVERYWHERE}).json()["classes"]
    assert counts[4]["total"] == scalar(
        f"SELECT count(*) FROM building_version WHERE floor_count BETWEEN 5 AND 6 AND {VALID}"
    )


def test_undetermined_is_separate_from_missing(client):
    query = {"attribute": "elevator_code", "month": MONTH}
    classes = client.get("/api/map/classes", params={"attribute": "elevator_code"}).json()["classes"]
    assert [c["role"] for c in classes] == ["value", "value", "undetermined", "missing"]
    counts = client.get("/api/map/counts", params={**query, **EVERYWHERE}).json()["classes"]
    for condition, count in (("= 9", counts[2]), ("IS NULL", counts[3])):
        assert count["total"] == scalar(
            f"SELECT count(*) FROM building_version WHERE elevator_code {condition} AND {VALID}"
        )


def test_interval_labels():
    assert [interval_label(None, 1945), interval_label(2, 3), interval_label(3, 5), interval_label(10, None)] == [
        "do 1944", "2", "3–4", "10+",
    ]


def test_unknown_attribute_is_404(client):
    assert client.get("/api/map/classes", params={"attribute": "code"}).status_code == 404


def test_completion_years_end_with_the_registry_periods(client):
    # dates of 31 Dec 1945, 1960, 1980 and 2000 stand for periods ending with that year
    classes = client.get("/api/map/classes", params={"attribute": "completion_year"}).json()
    assert [c["label"] for c in classes["classes"]] == [
        "do 1945", "1946–1960", "1961–1980", "1981–2000", "2001–2010", "2011–2020", "2021+", "nevyplněno",
    ]
