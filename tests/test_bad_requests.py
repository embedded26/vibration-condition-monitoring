"""Requests that a client gets wrong are refused; they never crash the service."""

import math

import pytest

from condition_monitor.db.models import Asset

BIG_ID = 2**40  # does not fit into the 32-bit column of PostgreSQL


@pytest.mark.parametrize("key", ["schlüssel", "\xff" * 20, ""])
def test_key_that_is_not_ascii_is_refused(client, key):
    r = client.get("/api/v1/assets", headers={"X-API-Key": key.encode("latin-1")})
    assert r.status_code == 401


def test_id_out_of_range_is_a_client_error(client):
    assert client.get(f"/api/v1/assets/{BIG_ID}").status_code in (404, 422)


def test_rejected_infinity_is_reported(client):
    r = client.post(
        "/api/v1/assets", content='{"name": Infinity}', headers={"Content-Type": "application/json"}
    )
    assert r.status_code == 422


@pytest.mark.parametrize("sent", ["length", "chunks"])
def test_large_body_without_the_key_is_refused(client, sent):
    body = b" " * (1024 * 1024 + 1)
    content = body if sent == "length" else iter([body[:1000], body[1000:]])
    r = client.post("/api/v1/assets", content=content, headers={"X-API-Key": "wrong"})
    assert r.status_code == 413


ASSET = {
    "name": "pump",
    "shaft_hz": 25,
    "bearing_elements": 9,
    "bearing_ball_mm": 8,
    "bearing_pitch_mm": 40,
}


@pytest.fixture
def readings(client):
    return f"/api/v1/assets/{client.post('/api/v1/assets', json=ASSET).json()['id']}/readings"


@pytest.mark.parametrize(
    "change",
    [
        {"sample_rate_hz": 200_000, "shaft_hz": 1e-320},
        {"samples": [1e300, -1e300] * 1024},
        {"ts": "2999-01-01T00:00:00Z"},
        {"ts": "0001-01-01T00:00:00+14:00"},
    ],
)
def test_impossible_reading_is_refused(client, readings, change):
    body = {"sample_rate_hz": 2048, "samples": [0.1, -0.1] * 1024}
    assert client.post(readings, json=body).status_code == 201
    assert client.post(readings, json=body | change).status_code == 422


def test_silent_sensor_gives_finite_features(client, readings):
    body = {"sample_rate_hz": 2048, "samples": [1e-90, -1e-90] * 1024}
    r = client.post(readings, json=body)
    assert r.status_code == 201
    assert r.json()["features"]["kurtosis"] == 0


@pytest.mark.parametrize("sizes", ['"bearing_ball_mm": 1', '"bearing_ball_mm": 1e-320'])
def test_impossible_bearing_is_refused(client, sizes):
    pitch = "Infinity" if sizes.endswith("1") else "40"
    r = client.post(
        "/api/v1/assets",
        content=f'{{"name": "x", "shaft_hz": 25, "bearing_elements": 9, {sizes}, '
        f'"bearing_pitch_mm": {pitch}}}',
        headers={"Content-Type": "application/json"},
    )
    assert r.status_code == 422
    assert client.get("/api/v1/assets").status_code == 200


@pytest.mark.parametrize("speed", ["inf", "nan", "-5"])
def test_impossible_speed_is_refused(client, readings, speed):
    url = readings.replace("readings", "bearing-frequencies")
    assert client.get(url, params={"shaft_hz": speed}).status_code == 422


def test_asset_of_an_older_version_can_be_read(client, db):
    db.add(Asset(name="old", shaft_hz=0.001, bearing_elements=9, bearing_ball_mm=math.inf))
    db.commit()
    assert client.get("/api/v1/assets").json()[0]["name"] == "old"
