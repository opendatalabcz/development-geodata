"""Filter states must add up and agree with their definition; options must cover the valid buildings."""

import json

import pytest

from month_counts import month_number
from test_coloring import EVERYWHERE, VALID, scalar

MONTH = month_number(2019, 3)
APARTMENT_BLOCK = 6


def counts(client, filters, **query):
    params = {"month": MONTH, **EVERYWHERE, **query, "filters": json.dumps(filters)}
    response = client.get("/api/map/counts", params=params)
    assert response.status_code == 200
    return response.json()


def test_states_add_up_to_all_buildings(client):
    result = counts(client, [{"attribute": "usage_type_code", "codes": [APARTMENT_BLOCK]},
                             {"attribute": "floor_count", "min": 3}])
    assert sum(s["total"] for s in result["states"]) == result["total"]
    assert sum(s["in_view"] for s in result["states"]) == result["in_view"]


def test_states_follow_the_definition(client):
    match, undetermined, no_match = counts(
        client, [{"attribute": "usage_type_code", "codes": [APARTMENT_BLOCK]}, {"attribute": "floor_count", "min": 3}]
    )["states"]
    where = f"FROM building_version WHERE {VALID} AND "
    assert match["total"] == scalar(f"SELECT count(*) {where} usage_type_code = 6 AND floor_count >= 3")
    # nothing known contradicts the filters, but something is missing
    assert undetermined["total"] == scalar(
        f"""SELECT count(*) {where} (usage_type_code = 6 OR usage_type_code IS NULL)
            AND (floor_count >= 3 OR floor_count IS NULL)
            AND (usage_type_code IS NULL OR floor_count IS NULL)"""
    )
    assert no_match["total"] > 0


def test_missing_values_can_be_chosen(client):
    match, undetermined, _ = counts(client, [{"attribute": "floor_count", "missing": True}])["states"]
    assert match["total"] == scalar(f"SELECT count(*) FROM building_version WHERE {VALID} AND floor_count IS NULL")
    assert undetermined["total"] == 0


def test_classes_count_only_matching_buildings(client):
    result = counts(client, [{"attribute": "usage_type_code", "codes": [APARTMENT_BLOCK]}], attribute="floor_count")
    assert sum(c["total"] for c in result["classes"]) == result["states"][0]["total"]


def test_area_filter(client):
    options = client.get("/api/filters/options", params={"attribute": "municipality_code", "month": MONTH}).json()
    largest = options["values"][0]
    match = counts(client, [{"attribute": "municipality_code", "codes": [largest["code"]]}])["states"][0]
    assert match["total"] == largest["count"]


@pytest.mark.parametrize("attribute", ["usage_type_code", "district_code"])
def test_options_cover_valid_buildings(client, attribute):
    options = client.get("/api/filters/options", params={"attribute": attribute, "month": MONTH}).json()
    assert sum(v["count"] for v in options["values"]) + options["missing"] == scalar(
        f"SELECT count(*) FROM building_version WHERE {VALID}"
    )
    assert all(v["label"] for v in options["values"])


def test_numeric_options_have_a_range(client):
    options = client.get("/api/filters/options", params={"attribute": "completion_year", "month": MONTH}).json()
    assert options["min"] < 1900 < options["max"]


@pytest.mark.parametrize("filters", ["not json", '{"attribute": "floor_count"}', '[{"attribute": "code"}]',
                                     '[{"attribute": "floor_count", "min": "3"}]'])
def test_bad_filters_are_422(client, filters):
    params = {"month": MONTH, **EVERYWHERE, "filters": filters}
    assert client.get("/api/map/counts", params=params).status_code == 422
