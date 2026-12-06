"""The building detail returns every version with names of values and the changes between versions."""

from main import pool

KURIM_69 = 23795298  # the building from the wireframe ui_design/wireframes/s4_detail_budovy.svg


def test_versions_and_changes(client):
    building = client.get(f"/api/buildings/{KURIM_69}").json()
    assert building["municipality"] == "Kuřim"
    first, second, third = building["versions"]
    assert [v["valid_from"] for v in (first, second, third)] == ["2015-09-01", "2022-07-01", "2024-02-01"]
    assert first["changed"] == []
    assert first["attributes"]["usage_type_code"] == "objekt k bydlení"
    assert second["attributes"]["usage_type_code"] == "rodinný dům"
    assert second["changed"] == ["usage_type_code"]
    assert "floor_count" in third["changed"]
    assert (second["attributes"]["floor_count"], third["attributes"]["floor_count"]) == (1, 2)
    assert third["valid_to"] is None


def test_removed_building_ends_with_removal(client):
    with pool.connection() as conn:
        code = conn.execute("SELECT min(code) FROM building_version WHERE end_reason = 'removed'").fetchone()[0]
    versions = client.get(f"/api/buildings/{code}").json()["versions"]
    assert versions[-1]["end_reason"] == "removed"
    assert versions[-1]["end_month"] is not None


def test_unknown_building_is_404(client):
    assert client.get("/api/buildings/1").status_code == 404
