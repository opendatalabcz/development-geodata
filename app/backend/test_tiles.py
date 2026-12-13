"""The tile endpoint returns a decodable vector tile with the attributes the map filters on."""

import mapbox_vector_tile

BRNO_TILE = (14, 8947, 5613)  # city centre


def test_tile_has_buildings_with_validity(client):
    z, x, y = BRNO_TILE
    response = client.get(f"/api/tiles/{z}/{x}/{y}.mvt")
    assert response.status_code == 200
    assert response.headers["content-type"] == "application/vnd.mapbox-vector-tile"
    features = mapbox_vector_tile.decode(response.content)["buildings"]["features"]
    assert len(features) > 100
    assert all({"code", "start_month"} <= f["properties"].keys() for f in features)
    assert any("end_month" not in f["properties"] for f in features)  # open versions
    assert {"Polygon", "MultiPolygon", "Point"} >= {f["geometry"]["type"] for f in features}


def test_tile_is_gzipped_only_if_the_client_accepts_it(client):
    url = "/api/tiles/{}/{}/{}.mvt".format(*BRNO_TILE)
    compressed = client.get(url, headers={"Accept-Encoding": "gzip"})
    plain = client.get(url, headers={"Accept-Encoding": "identity"})
    assert compressed.headers["content-encoding"] == "gzip"
    assert "content-encoding" not in plain.headers
    assert compressed.content == plain.content  # the test client decompresses


def test_unchanged_tile_is_304(client):
    url = "/api/tiles/{}/{}/{}.mvt".format(*BRNO_TILE)
    etag = client.get(url).headers["etag"]
    assert client.get(url, headers={"If-None-Match": etag}).status_code == 304
    assert client.get(url, headers={"If-None-Match": 'W/"other"'}).status_code == 200


def test_empty_tile_is_204(client):
    assert client.get("/api/tiles/14/0/0.mvt").status_code == 204


def test_tile_outside_the_grid_is_404(client):
    assert client.get("/api/tiles/2/4/0.mvt").status_code == 404


def test_dataset_range(client):
    data = client.get("/api/dataset").json()
    assert data["first_month"] < data["first_snapshot_month"] < data["last_snapshot_month"]


def test_tile_marks_last_versions_of_removed_buildings(client):
    z, x, y = BRNO_TILE
    features = mapbox_vector_tile.decode(client.get(f"/api/tiles/{z}/{x}/{y}.mvt").content)["buildings"]["features"]
    removed = [f["properties"] for f in features if f["properties"].get("removed")]
    assert removed
    assert all("end_month" in p for p in removed)  # a removed version is closed
