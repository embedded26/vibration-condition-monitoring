from datetime import UTC, datetime, timedelta

from condition_monitor.config import get_settings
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


def test_reading_rejects_too_few_revolutions(client):
    a = create(client)
    samples = waveform(fs=10_240, seconds=0.025, one_x=4.0).tolist()
    r = client.post(
        f"/api/v1/assets/{a['id']}/readings", json={"sample_rate_hz": 10_240, "samples": samples}
    )
    assert r.status_code == 422 and "too short" in r.json()["detail"]
    assert client.get("/api/v1/findings").json() == []


def health(client, asset):
    return client.get(f"/api/v1/assets/{asset['id']}/health").json()


def test_findings_clear_after_healthy_readings(client):
    a = create(client)
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    post_reading(client, a["id"], ts=t0, one_x=6.0, seed=1)
    for day in (1, 2):
        post_reading(client, a["id"], ts=t0 + timedelta(days=day), seed=day)
    assert health(client, a)["status"] == "alarm"  # two healthy readings are not enough

    post_reading(client, a["id"], ts=t0 + timedelta(days=3), seed=3)
    h = health(client, a)
    assert (h["status"], h["zone"], h["open_findings"]) == ("ok", "A", [])
    history = client.get("/api/v1/findings", params={"cleared": True}).json()
    assert {f["code"] for f in history} == {"ISO_ZONE_D", "UNBALANCE"}
    assert all(f["cleared_at"].startswith("2026-01-04") for f in history)
    assert client.get("/api/v1/findings", params={"cleared": False}).json() == []

    post_reading(client, a["id"], ts=t0 + timedelta(days=4), one_x=6.0, seed=4)
    assert health(client, a)["status"] == "alarm"  # a fault that returns is reported again


def test_only_findings_no_longer_seen_clear(client):
    a = create(client)
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    for day, one_x in enumerate((6.0, 2.0, 2.0, 2.0)):
        post_reading(client, a["id"], ts=t0 + timedelta(days=day), one_x=one_x, seed=day)
    h = health(client, a)
    assert h["status"] == "watch"
    assert {f["code"] for f in h["open_findings"]} == {"UNBALANCE"}


def test_late_reading_does_not_reopen_an_alarm(client):
    a = create(client)
    b = create(client, dict(PUMP, name="pump-02"))
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    post_reading(client, b["id"], ts=t0, one_x=6.0, seed=9)
    for day in (1, 2, 3):
        post_reading(client, a["id"], ts=t0 + timedelta(days=day), seed=day)
    post_reading(client, a["id"], ts=t0, one_x=6.0, seed=4)
    assert health(client, a)["status"] == "ok"
    assert health(client, b)["status"] == "alarm"  # other assets are left alone


def _post_days(client, asset, days, **kw):
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    for day in days:
        post_reading(client, asset["id"], ts=t0 + timedelta(days=day), seed=day, **kw)


def test_faulty_machine_does_not_become_the_baseline(client):
    a = create(client)
    bpfo = bearing_frequencies(BearingGeometry(9, 7.94, 39.04), 24.75).bpfo
    _post_days(client, a, range(6), one_x=4.0)  # unbalance
    _post_days(client, a, range(6, 12), bpfo_hz=bpfo, bearing_amp_g=1.0)  # zone A, but damaged
    h = health(client, a)
    assert h["baseline_ready"] is False
    assert h["baseline_note"] == "0 of 10 usable readings; 12 show a fault or a stopped machine"

    _post_days(client, a, range(12, 22))  # repaired
    h = health(client, a)
    assert (h["baseline_ready"], h["baseline_note"]) == (True, None)
    r = post_reading(client, a["id"], one_x=4.0, seed=50)
    assert "ANOMALY" in {f["code"] for f in r["findings"]}


def test_stopped_machine_does_not_become_the_baseline(client):
    a = create(client)
    _post_days(client, a, range(10), one_x=0, two_x=0, three_x=0, noise_g=0.0005)
    assert health(client, a)["baseline_ready"] is False


def test_rebuilding_the_baseline_from_faulty_readings_needs_consent(client):
    a = create(client)
    _post_days(client, a, range(3), one_x=4.0)
    url = f"/api/v1/assets/{a['id']}/baseline"
    refused = client.post(url, json={"last_n": 3})
    assert refused.status_code == 409 and "accept_faults" in refused.json()["detail"]
    assert client.post(url, json={"last_n": 3, "accept_faults": True}).status_code == 200


def test_baseline_can_be_rebuilt_from_anomalous_but_healthy_readings(client):
    a = create(client)
    _post_days(client, a, range(10), one_x=0.4)
    _post_days(client, a, range(10, 13), one_x=1.0)  # runs differently after an overhaul
    assert {f["code"] for f in health(client, a)["open_findings"]} == {"ANOMALY"}
    assert client.post(f"/api/v1/assets/{a['id']}/baseline", json={"last_n": 3}).status_code == 200


def test_zone_limits_of_an_asset(client):
    small = create(client, {"name": "s", "shaft_hz": 24.75, "zone_limits_mm_s": [0.3, 0.6, 0.8]})
    assert post_reading(client, small["id"], seed=1)["zone"] == "D"
    assert health(client, small)["zone_limits_mm_s"] == {"A/B": 0.3, "B/C": 0.6, "C/D": 0.8}
    back = client.put(f"/api/v1/assets/{small['id']}", json={"shaft_hz": 24.75}).json()
    assert back["zone_limits_mm_s"] is None
    assert post_reading(client, small["id"], seed=1)["zone"] == "A"
    for bad in ([1, 1, 2], [3, 2, 1], [0, 1, 2], [1, 2]):
        body = {"name": "t", "shaft_hz": 25, "zone_limits_mm_s": bad}
        assert client.post("/api/v1/assets", json=body).status_code == 422


STILL = {"one_x": 0, "two_x": 0, "three_x": 0, "noise_g": 0}


def test_a_dead_sensor_does_not_clear_an_alarm(client):
    a = create(client)
    _post_days(client, a, range(3))
    _post_days(client, a, range(3, 4), one_x=6.0)
    _post_days(client, a, range(4, 8), **STILL)
    h = health(client, a)
    assert (h["status"], h["zone"], h["health_index"]) == ("alarm", None, None)
    assert "dead sensor" in h["status_note"]
    assert h["last_reading_at"].startswith("2026-01-08")
    assert h["trend"]["points"] == 4  # the silent readings do not pull the trend down

    _post_days(client, a, range(8, 10))
    assert health(client, a)["status"] == "alarm"
    _post_days(client, a, range(10, 11))  # the third reading of the running machine
    h = health(client, a)
    assert (h["status"], h["status_note"], h["zone"]) == ("ok", None, "A")


def test_a_machine_without_vibration_is_not_reported_as_healthy(client):
    a = create(client)
    assert health(client, a)["status_note"] == "no reading yet"
    _post_days(client, a, range(2))
    _post_days(client, a, range(2, 3), **STILL)
    h = health(client, a)
    assert (h["status"], h["zone"], h["health_index"]) == ("no_data", None, None)


def test_an_old_reading_is_not_reported_as_healthy(client, monkeypatch):
    monkeypatch.setenv("READING_MAX_AGE_DAYS", "35")
    get_settings.cache_clear()
    good, bad = create(client), create(client, dict(PUMP, name="pump-02"))
    now = datetime.now(UTC)
    post_reading(client, good["id"], ts=now - timedelta(days=36), seed=1)
    post_reading(client, bad["id"], ts=now - timedelta(days=36), one_x=6.0, seed=1)
    h = health(client, good)
    assert (h["status"], h["zone"]) == ("no_data", None)
    assert h["status_note"] == "the latest reading is more than 35 days old"
    h = health(client, bad)
    assert (h["status"], h["zone"]) == ("alarm", "D")

    post_reading(client, good["id"], ts=now - timedelta(days=34), seed=2)
    assert health(client, good)["status"] == "ok"


def test_a_reading_sent_again_is_stored_once(client):
    a = create(client)
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    post_reading(client, a["id"], ts=t0, one_x=6.0, seed=1)
    ids = {post_reading(client, a["id"], ts=t0 + timedelta(days=1), seed=2)["id"] for _ in "123"}
    assert len(ids) == 1
    assert health(client, a)["status"] == "alarm"
    # Another waveform at the same time, for example from a second direction, is a new reading.
    assert post_reading(client, a["id"], ts=t0 + timedelta(days=1), seed=3)["id"] not in ids
