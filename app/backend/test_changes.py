"""Changes between snapshots for the Změny page."""

import math

import mapbox_vector_tile

from month_counts import month_number

KURIM = "municipality:583251"
FIRST_SNAPSHOT = month_number(2015, 9)
LAST = month_number(2026, 8)
KURIM_1146 = 23806061


def get(client, path, **params):
    response = client.get(path, params=params)
    assert response.status_code == 200, response.text
    return response.json()


def test_timeline_starts_after_the_first_snapshot(client):
    result = get(client, "/api/changes/timeline", area=KURIM)
    assert result["first_month"] == FIRST_SNAPSHOT + 1
    assert len(result["new"]) == len(result["removed"]) == len(result["changed"]) == LAST - FIRST_SNAPSHOT


def test_counts_of_the_wireframe(client):
    # ui_design/wireframes/s5_zmeny.svg: Kuřim, 01/2018 to 12/2020
    result = get(client, "/api/changes/list", start=month_number(2018, 1), end=month_number(2020, 12), area=KURIM)
    counts = result["counts"]
    assert (counts["new"], counts["removed"], counts["usage"]) == (77, 60, 23)
    assert result["listed"] == sum(counts[kind] for kind in ("new", "removed", "usage", "floors"))
    # filled in values are changes of the building, but not listed
    assert counts["changed"] > counts["usage"] + counts["floors"]


def test_timeline_adds_up_to_the_list(client):
    timeline = get(client, "/api/changes/timeline", area=KURIM)
    start, end = month_number(2018, 1), month_number(2020, 12)
    i, j = start - timeline["first_month"], end - timeline["first_month"] + 1
    counts = get(client, "/api/changes/list", start=start, end=end, area=KURIM)["counts"]
    assert sum(timeline["new"][i:j]) == counts["new"]
    assert sum(timeline["removed"][i:j]) == counts["removed"]


def test_a_version_changing_usage_and_floors_gives_two_rows(client):
    items = get(client, "/api/changes/list", start=month_number(2020, 12), end=month_number(2020, 12), area=KURIM)["items"]
    rows = {item["kind"]: item for item in items if item["code"] == KURIM_1146}
    assert (rows["usage"]["before"], rows["usage"]["after"]) == ("objekt k bydlení", "rodinný dům")
    assert (rows["floors"]["before"], rows["floors"]["after"]) == (1, 2)
    assert rows["usage"]["house_numbers"] == ["1146"]
    assert rows["usage"]["center"] is not None


def test_list_goes_from_the_newest_in_pages(client):
    params = {"start": FIRST_SNAPSHOT, "end": LAST, "area": KURIM}
    first = get(client, "/api/changes/list", **params)
    second = get(client, "/api/changes/list", offset=len(first["items"]), **params)
    months = [item["month"] for item in first["items"] + second["items"]]
    assert months == sorted(months, reverse=True)
    # the first snapshot has nothing to compare with
    assert first["from"] == FIRST_SNAPSHOT + 1


def test_period_must_not_end_before_it_starts(client):
    assert client.get("/api/changes/list", params={"start": LAST, "end": LAST - 1}).status_code == 400


def test_unknown_area_is_404(client):
    assert client.get("/api/changes/timeline", params={"area": "municipality:1"}).status_code == 404


def test_tiles_date_the_changes_of_a_building(client):
    # Kuřim 1146: in the registry from the first snapshot, usage and floors changed in 12/2020
    items = get(client, "/api/changes/list", start=month_number(2020, 12), end=month_number(2020, 12), area=KURIM)["items"]
    lng, lat = next(item["center"] for item in items if item["code"] == KURIM_1146)
    z = 16
    n = 2**z
    x = int((lng + 180) / 360 * n)
    y = int((1 - math.asinh(math.tan(math.radians(lat))) / math.pi) / 2 * n)
    features = mapbox_vector_tile.decode(client.get(f"/api/tiles/{z}/{x}/{y}.mvt").content)["buildings"]["features"]
    versions = sorted(
        (f["properties"] for f in features if f["properties"]["code"] == KURIM_1146), key=lambda p: p["start_month"]
    )
    assert versions
    assert {v["registered"] for v in versions} == {FIRST_SNAPSHOT}
    assert "last_change" not in versions[0]
    assert versions[-1]["last_change"] >= month_number(2020, 12)
