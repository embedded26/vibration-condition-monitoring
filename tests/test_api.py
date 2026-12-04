from datetime import UTC, datetime, timedelta

from condition_monitor.services.signal import BearingGeometry, bearing_frequencies
from condition_monitor.services.synth import waveform

FS = 4096
PUMP = {
    "name": "pump-01",
    "shaft_hz": 24.75,
    "machine_group": "group2",
    "foundation": "rigid",
    "bearing_elements": 9,
    "bearing_ball_mm": 7.94,
    "bearing_pitch_mm": 39.04,
}


def post_reading(client, asset_id, ts=None, **kw):
    x = waveform(fs=FS, seconds=1.0, **kw)
    body = {"sample_rate_hz": FS, "samples": x.tolist()}
    if ts:
        body["ts"] = ts.isoformat()
    r = client.post(f"/api/v1/assets/{asset_id}/readings", json=body)
    assert r.status_code == 201, r.text
    return r.json()


def create(client, spec=PUMP):
    r = client.post("/api/v1/assets", json=spec)
    assert r.status_code == 201, r.text
    return r.json()


def test_auth(client):
    client.headers["X-API-Key"] = "nope"
    assert client.get("/api/v1/assets").status_code == 401


def test_health_public(client):
    client.headers.pop("X-API-Key")
    assert client.get("/health/live").status_code == 200


def test_asset_crud_and_validation(client):
    a = create(client)
    assert client.post("/api/v1/assets", json=PUMP).status_code == 409
    bad = dict(PUMP, name="x", bearing_ball_mm=None)
    assert client.post("/api/v1/assets", json=bad).status_code == 422
    bad2 = dict(PUMP, name="y", bearing_ball_mm=50)
    assert client.post("/api/v1/assets", json=bad2).status_code == 422
    upd = {k: v for k, v in PUMP.items() if k != "name"} | {"shaft_hz": 30}
    assert client.put(f"/api/v1/assets/{a['id']}", json=upd).json()["shaft_hz"] == 30
    assert client.delete(f"/api/v1/assets/{a['id']}").status_code == 204
    assert client.get(f"/api/v1/assets/{a['id']}").status_code == 404


def test_bearing_frequencies_endpoint(client):
    a = create(client)
    bf = client.get(f"/api/v1/assets/{a['id']}/bearing-frequencies").json()
    assert round(bf["bpfo"], 1) == 88.7
    no_bearing = create(client, {"name": "m", "shaft_hz": 50})
    assert client.get(f"/api/v1/assets/{no_bearing['id']}/bearing-frequencies").status_code == 409


def test_reading_rejects_short_window(client):
    a = create(client)
    r = client.post(
        f"/api/v1/assets/{a['id']}/readings", json={"sample_rate_hz": FS, "samples": [0.0] * 10}
    )
    assert r.status_code == 422


def test_baseline_anomaly_and_health(client):
    a = create(client)
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    for i in range(10):  # commissioning -> automatic baseline after 10 readings
        post_reading(client, a["id"], ts=t0 + timedelta(days=i), seed=i)
    assert client.get(f"/api/v1/assets/{a['id']}").json()["baseline_built_at"] is not None
    healthy = client.get(f"/api/v1/assets/{a['id']}/health").json()
    assert healthy["status"] == "ok" and healthy["zone"] == "A"

    for i in range(10, 16):  # unbalance growing
        r = post_reading(
            client, a["id"], ts=t0 + timedelta(days=i), seed=i, one_x=0.8 + (i - 9) * 0.6
        )
    assert r["zone"] in ("C", "D")
    codes = {f["code"] for f in r["findings"]}
    assert {"UNBALANCE", "ANOMALY"} <= codes
    h = client.get(f"/api/v1/assets/{a['id']}/health").json()
    assert h["status"] in ("watch", "alarm")
    assert h["trend"]["slope_mm_s_per_day"] > 0
    assert h["health_index"] < healthy["health_index"]


def test_bearing_fault_via_api(client):
    a = create(client)
    bf = bearing_frequencies(BearingGeometry(9, 7.94, 39.04), 24.75)
    r = post_reading(client, a["id"], bpfo_hz=bf.bpfo, bearing_amp_g=1.0, seed=5)
    assert any(f["code"] == "BEARING_OUTER_RACE" for f in r["findings"])


def test_findings_filter_and_ack(client):
    a = create(client)
    post_reading(client, a["id"], one_x=6.0, seed=1)
    crit = client.get("/api/v1/findings", params={"severity": "critical"}).json()
    assert crit and all(f["severity"] == "critical" for f in crit)
    ack = client.post(f"/api/v1/findings/{crit[0]['id']}/ack").json()
    assert ack["acknowledged"] is True
    assert client.post("/api/v1/findings/9999/ack").status_code == 404


def test_manual_baseline_rebuild(client):
    a = create(client)
    assert client.post(f"/api/v1/assets/{a['id']}/baseline", json={"last_n": 5}).status_code == 409
    for i in range(3):
        post_reading(client, a["id"], seed=i)
    r = client.post(f"/api/v1/assets/{a['id']}/baseline", json={"last_n": 5})
    assert r.status_code == 200 and r.json()["baseline_built_at"]


def test_readings_list(client):
    a = create(client)
    post_reading(client, a["id"], seed=1)
    rows = client.get(f"/api/v1/assets/{a['id']}/readings").json()
    assert len(rows) == 1 and "velocity_rms_mm_s" in rows[0]["features"]
