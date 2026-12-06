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
@pytest.mark.parametrize("method", ["fixed", "quantiles"])
def test_class_counts_add_up(client, attribute, method):
    query = {"attribute": attribute, "method": method, "month": MONTH}
    classes = client.get("/api/map/classes", params=query).json()["classes"]
    counts = client.get("/api/map/counts", params={**query, **BRNO_CENTRE}).json()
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
    labels = [c["label"] for c in client.get("/api/map/classes", params=query).json()["classes"]]
    assert labels == ["0–1", "2", "3–4", "5–9", "10+", "nevyplněno"]
    counts = client.get("/api/map/counts", params={**query, **EVERYWHERE}).json()["classes"]
    assert counts[2]["total"] == scalar(
        f"SELECT count(*) FROM building_version WHERE floor_count BETWEEN 3 AND 4 AND {VALID}"
    )


def test_undetermined_is_separate_from_missing(client):
    query = {"attribute": "elevator_code", "month": MONTH}
    classes = client.get("/api/map/classes", params=query).json()["classes"]
    assert [c["role"] for c in classes] == ["value", "value", "undetermined", "missing"]
    counts = client.get("/api/map/counts", params={**query, **EVERYWHERE}).json()["classes"]
    for condition, count in (("= 9", counts[2]), ("IS NULL", counts[3])):
        assert count["total"] == scalar(
            f"SELECT count(*) FROM building_version WHERE elevator_code {condition} AND {VALID}"
        )


def test_quantiles_of_area_have_similar_sizes(client):
    query = {"attribute": "built_up_area", "method": "quantiles", "month": MONTH}
    counts = client.get("/api/map/counts", params={**query, **EVERYWHERE}).json()["classes"][:-1]
    totals = [c["total"] for c in counts]
    assert len(totals) == 5
    assert max(totals) < 1.15 * min(totals)


def test_interval_labels():
    assert [interval_label(None, 1945), interval_label(2, 3), interval_label(3, 5), interval_label(10, None)] == [
        "do 1944", "2", "3–4", "10+",
    ]


def test_unknown_attribute_is_404(client):
    assert client.get("/api/map/classes", params={"attribute": "code", "month": MONTH}).status_code == 404
