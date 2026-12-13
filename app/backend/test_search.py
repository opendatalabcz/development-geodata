"""The search finds areas and buildings; an area restricts the counts to its buildings."""

from month_counts import month_number
from test_coloring import EVERYWHERE, VALID, scalar

MONTH = month_number(2019, 3)


def search(client, q):
    response = client.get("/api/search", params={"q": q})
    assert response.status_code == 200
    return response.json()


def test_area_without_diacritics(client):
    areas = search(client, "kralovo")["areas"]
    assert [(a["kind"], a["name"], a["municipality"]) for a in areas] == [("district", "Královo Pole", "Brno")]
    west, south, east, north = areas[0]["bbox"]
    assert 16 < west < east < 17 and 49 < south < north < 50


def test_municipalities_come_before_parts(client):
    kinds = [a["kind"] for a in search(client, "Šlapanice")["areas"]]
    assert kinds[0] == "municipality" and "district" in kinds


def test_house_number_in_named_area(client):
    buildings = search(client, "č. p. 1 Kuřim")["buildings"]
    assert buildings and all(b["label"].endswith(", Kuřim") and " 1," in b["label"] for b in buildings)
    assert search(client, "c p 1 kurim")["buildings"] == buildings


def test_building_code(client):
    code = scalar("SELECT code FROM building_version WHERE house_numbers IS NOT NULL LIMIT 1")
    buildings = search(client, str(code))["buildings"]
    assert [b["code"] for b in buildings] == [code]
    assert buildings[0]["center"] is None or len(buildings[0]["center"]) == 2


def test_nothing_found(client):
    assert search(client, "zzzz") == {"areas": [], "buildings": []}
    assert search(client, "zzzz 1") == {"areas": [], "buildings": []}


def test_counts_in_area(client):
    area = search(client, "Kuřim")["areas"][0]
    params = {"month": MONTH, **EVERYWHERE, "area": f"municipality:{area['code']}"}
    counts = client.get("/api/map/counts", params=params).json()
    assert counts["total"] == scalar(
        f"SELECT count(*) FROM building_version WHERE municipality_code = {area['code']} AND {VALID}"
    )
    options = client.get("/api/filters/options", params={"attribute": "usage_type_code", "month": MONTH,
                                                         "area": params["area"]}).json()
    assert sum(v["count"] for v in options["values"]) + options["missing"] == counts["total"]


def test_unknown_area_is_404(client):
    params = {"month": MONTH, **EVERYWHERE, "area": "municipality:1"}
    assert client.get("/api/map/counts", params=params).status_code == 404


def test_area_by_kind_and_code(client):
    area = client.get("/api/areas/municipality/583251").json()
    assert area["name"] == "Kuřim" and area["kind"] == "municipality" and len(area["bbox"]) == 4
    assert client.get("/api/areas/municipality/1").status_code == 404
    assert client.get("/api/areas/street/583251").status_code == 404
