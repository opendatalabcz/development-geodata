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


def test_construction_years_start_with_the_first_exact_year(client):
    result = get(client, "/api/stats/construction", month=LAST, area=KURIM)
    assert [y["year"] for y in result["years"]] == list(range(2001, 2027))
    early = get(client, "/api/stats/construction", month=month_number(2010, 5), area=KURIM)
    assert early["years"][-1]["year"] == 2010


def test_construction_periods_count_buildings_with_a_year(client):
    result = get(client, "/api/stats/construction", month=LAST, area=KURIM)
    periods = result["periods"]
    assert [p["label"] for p in periods][-3:] == ["2001–10", "2011–20", "od 2021"]
    # usage counts every building with a year, material only those with a construction code too
    assert sum(sum(p["usage"]) for p in periods) == result["with_year"] <= result["total"] == 3668
    assert 0 < sum(sum(p["material"]) for p in periods) <= result["with_year"]
    assert periods[1]["label"] == "1920–45" and sum(periods[1]["usage"]) > 100
    assert len(result["usage_groups"]) == 6 and result["usage_groups"][-1] == "ostatní"
    assert all(len(p["usage"]) == 6 and len(p["material"]) == len(result["material_groups"]) for p in periods)
    # the period 2001–10 holds the same buildings as its single years
    in_years = sum(y["count"] for y in result["years"] if y["year"] <= 2010)
    assert sum(periods[-3]["usage"]) == in_years


def test_construction_leaves_out_periods_after_the_month(client):
    early = get(client, "/api/stats/construction", month=month_number(1975, 6), area=KURIM)
    assert early["periods"][-1]["label"] == "1971–80"
    assert early["years"] == []


def relation(client, x, y, **params):
    return get(client, "/api/stats/relation", month=LAST, area=KURIM, x=x, y=y, **params)


def values(x, y):
    """Values of two attributes of Kuřim's buildings valid in LAST, where both are filled in."""
    from main import pool
    from stats import SQL_VALUES, VALID

    with pool.connection() as conn:
        return conn.execute(
            f"""SELECT {SQL_VALUES[x]}, {SQL_VALUES[y]} FROM building_version
                WHERE {VALID} AND municipality_code = 583251
                  AND {SQL_VALUES[x]} IS NOT NULL AND {SQL_VALUES[y]} IS NOT NULL""",
            {"month": LAST},
        ).fetchall()


def ranks(column):
    """Ranks from 1, tied values sharing the mean of their ranks."""
    order = sorted(column)
    first = {}
    for i, v in enumerate(order):
        first.setdefault(v, i)
    return [first[v] + 1 + (order.count(v) - 1) / 2 for v in column]


def pearson(a, b):
    n = len(a)
    ma, mb = sum(a) / n, sum(b) / n
    cov = sum((p - ma) * (q - mb) for p, q in zip(a, b))
    return cov / (sum((p - ma) ** 2 for p in a) * sum((q - mb) ** 2 for q in b)) ** 0.5


def test_relation_leaves_out_undetermined_and_missing_values(client):
    result = relation(client, "construction_type_code", "usage_type_code")
    labels = result["x"]["classes"] + result["y"]["classes"]
    assert not any("nezjištěno" in label or label == "nevyplněno" for label in labels)
    assert len(result["counts"]) == len(result["x"]["classes"])
    assert all(len(row) == len(result["y"]["classes"]) and sum(row) for row in result["counts"])
    assert 0 < result["used"] == sum(map(sum, result["counts"])) < result["total"] == 3668


def test_cramers_v_of_known_tables():
    from stats import cramers_v

    assert cramers_v([[10, 0], [0, 10]]) == pytest.approx(1)
    assert cramers_v([[5, 5], [5, 5]]) == pytest.approx(0)
    # expected 20, 30 / 20, 30, so chi2 = 2 * (100/20 + 100/30) for n = 100
    assert cramers_v([[30, 20], [10, 40]]) == pytest.approx((50 / 3 / 100) ** 0.5)


@pytest.mark.parametrize(
    "x, y, name",
    [("construction_type_code", "usage_type_code", "cramer_v"), ("floor_count", "elevator_code", "eta"),
     ("built_up_area", "floor_count", "spearman")],
)
def test_relation_measure_does_not_depend_on_the_order(client, x, y, name):
    one, other = relation(client, x, y), relation(client, y, x)
    assert one["measure"]["name"] == other["measure"]["name"] == name
    assert one["measure"]["value"] == pytest.approx(other["measure"]["value"])
    assert [list(column) for column in zip(*one["counts"])] == other["counts"]


def test_spearman_matches_ranks_computed_here(client):
    pairs = values("built_up_area", "floor_count")
    expected = pearson(ranks([p[0] for p in pairs]), ranks([p[1] for p in pairs]))
    assert relation(client, "built_up_area", "floor_count")["measure"]["value"] == pytest.approx(expected)


def test_eta_matches_group_means_computed_here(client):
    pairs = values("floor_count", "usage_type_code")
    measure = relation(client, "floor_count", "usage_type_code")
    shown = set(measure["y"]["classes"])
    from main import pool
    with pool.connection() as conn:
        names = dict(conn.execute(
            "SELECT code, name FROM codelist_value WHERE attribute = %s", ("usage_type_code",)
        ).fetchall())
    # codes outside the top classes are "ostatní", which is shown
    top = {code for code, name in names.items() if name in shown}
    groups = {}
    for floors, code in pairs:
        if names.get(code) not in ("Nezjištěno", "Nedefinováno"):
            groups.setdefault(code if code in top else "ostatní", []).append(floors)
    all_values = [v for g in groups.values() for v in g]
    mean = sum(all_values) / len(all_values)
    between = sum(len(g) * (sum(g) / len(g) - mean) ** 2 for g in groups.values())
    total = sum((v - mean) ** 2 for v in all_values)
    assert measure["measure"]["value"] == pytest.approx((between / total) ** 0.5)


def test_relation_needs_two_different_known_attributes(client):
    assert client.get("/api/stats/relation", params={"month": LAST, "x": "floor_count", "y": "floor_count"}).status_code == 400
    assert client.get("/api/stats/relation", params={"month": LAST, "x": "floor_count", "y": "nope"}).status_code == 404
