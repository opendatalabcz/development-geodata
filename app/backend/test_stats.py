"""Summary cards and distributions of the analysis page."""

import pytest

from month_counts import month_number

KURIM = "municipality:583251"
LAST = month_number(2026, 8)
FIRST_SNAPSHOT = month_number(2015, 9)


def get(client, path, **params):
    response = client.get(path, params=params)
    assert response.status_code == 200
    return response.json()


def test_summary_counts_buildings_valid_in_the_month(client):
    # the same numbers as test_month_counts
    assert get(client, "/api/stats/summary", month=LAST, area=KURIM)["current"]["count"] == 3668
    assert get(client, "/api/stats/summary", month=month_number(2005, 12), area=KURIM)["current"]["count"] == 1311


def test_averages_say_how_many_buildings_they_come_from(client):
    current = get(client, "/api/stats/summary", month=LAST, area=KURIM)["current"]
    for card in ("mean_area", "median_floors", "units"):
        assert 0 < current[card]["known"] <= current["count"]


@pytest.mark.parametrize(
    ("month", "comparable"),
    [(LAST, True), (month_number(2010, 6), True), (FIRST_SNAPSHOT, False), (month_number(2016, 8), False),
     (month_number(2016, 9), True)],
)
def test_year_before_is_left_out_across_the_first_snapshot(client, month, comparable):
    result = get(client, "/api/stats/summary", month=month, area=KURIM)
    assert (result["year_before"] is not None) == comparable


def test_buildings_first_recorded_in_the_first_snapshot_are_not_new(client):
    # about 50,000 buildings without a completion year enter Brno in 09/2015
    result = get(client, "/api/stats/summary", month=FIRST_SNAPSHOT, area="municipality:582786")
    assert result["last_year"]["new"] < 2000


def test_removals_are_known_only_from_the_snapshots(client):
    before = get(client, "/api/stats/summary", month=month_number(2012, 12))
    assert before["last_year"]["removed"] == 0 and not before["removed_known"]
    assert get(client, "/api/stats/summary", month=LAST)["removed_known"]


@pytest.mark.parametrize("area", [KURIM, None])
def test_distributions_add_up_to_the_count(client, area):
    params = {"month": LAST} | ({"area": area} if area else {})
    count = get(client, "/api/stats/summary", **params)["current"]["count"]
    charts = get(client, "/api/stats/distributions", **params)
    assert len(charts) == 12
    for chart in charts:
        assert sum(c["count"] for c in chart["classes"]) + chart["missing"] == count, chart["attribute"]


def test_unknown_area_is_404(client):
    assert client.get("/api/stats/summary", params={"month": LAST, "area": "municipality:1"}).status_code == 404
