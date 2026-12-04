"""Simulated wireless vibration sensors posting waveforms to the API.

Three demo assets are created (if missing):
  * pump-01   healthy, then develops unbalance gradually
  * fan-02    healthy, then develops an outer-race bearing defect
  * motor-03  stays healthy

Usage:
  API_URL=http://localhost:8000 API_KEY=... python scripts/sensor_simulator.py [--once]
  --once posts 30 daily readings per asset (time-compressed history) and exits.
"""

import argparse
import json
import os
import sys
import time
import urllib.error
import urllib.request
from datetime import UTC, datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))

from condition_monitor.services.signal import BearingGeometry, bearing_frequencies  # noqa: E402
from condition_monitor.services.synth import waveform  # noqa: E402

API_URL = os.environ.get("API_URL", "http://localhost:8000").rstrip("/")
API_KEY = os.environ.get("API_KEY", "")
FS = 10_240

ASSETS = [
    {
        "name": "pump-01",
        "location": "Line 1 / cooling water",
        "shaft_hz": 24.75,
        "machine_group": "group2",
        "foundation": "rigid",
        "bearing_elements": 9,
        "bearing_ball_mm": 7.94,
        "bearing_pitch_mm": 39.04,
    },
    {
        "name": "fan-02",
        "location": "Line 1 / exhaust",
        "shaft_hz": 29.5,
        "machine_group": "group2",
        "foundation": "flexible",
        "bearing_elements": 8,
        "bearing_ball_mm": 7.5,
        "bearing_pitch_mm": 33.5,
    },
    {
        "name": "motor-03",
        "location": "Line 2 / conveyor",
        "shaft_hz": 49.6,
        "machine_group": "group2",
        "foundation": "rigid",
    },
]


def call(method, path, body=None):
    req = urllib.request.Request(
        API_URL + path,
        method=method,
        data=json.dumps(body).encode() if body else None,
        headers={"Content-Type": "application/json", "X-API-Key": API_KEY},
    )
    with urllib.request.urlopen(req, timeout=30) as resp:
        return json.loads(resp.read() or b"null")


def ensure_assets():
    existing = {a["name"]: a for a in call("GET", "/api/v1/assets")}
    for spec in ASSETS:
        if spec["name"] not in existing:
            existing[spec["name"]] = call("POST", "/api/v1/assets", spec)
    return existing


def signal_for(name, step, shaft_hz):
    degrade = max(0, step - 12)  # healthy commissioning period first
    if name == "pump-01":
        return waveform(fs=FS, shaft_hz=shaft_hz, one_x=0.8 + 0.25 * degrade, seed=step)
    if name == "fan-02":
        geom = BearingGeometry(8, 7.5, 33.5)
        bpfo = bearing_frequencies(geom, shaft_hz).bpfo
        return waveform(
            fs=FS,
            shaft_hz=shaft_hz,
            one_x=1.1,
            bpfo_hz=bpfo,
            bearing_amp_g=0.08 * degrade,
            seed=1000 + step,
        )
    return waveform(fs=FS, shaft_hz=shaft_hz, one_x=0.6, seed=2000 + step)


def wait_for_api(timeout=120):
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            call("GET", "/health/ready")
            return
        except (urllib.error.URLError, ConnectionError):
            time.sleep(2)
    raise SystemExit("API not reachable")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--interval", type=float, default=5.0)
    parser.add_argument(
        "--once",
        action="store_true",
        help="post a full demo history (30 readings per asset) and exit",
    )
    args = parser.parse_args()
    wait_for_api()
    assets = ensure_assets()
    steps = range(30) if args.once else iter(int, 1)
    for step, _ in enumerate(steps):
        for spec in ASSETS:
            asset = assets[spec["name"]]
            x = signal_for(spec["name"], step, spec["shaft_hz"])
            body = {"sample_rate_hz": FS, "samples": [round(v, 5) for v in x.tolist()]}
            if args.once:  # one reading per day over the last 30 days
                body["ts"] = (datetime.now(UTC) - timedelta(days=30 - step)).isoformat()
            r = call("POST", f"/api/v1/assets/{asset['id']}/readings", body)
            codes = ",".join(f["code"] for f in r["findings"]) or "-"
            print(
                f"step={step:3d} {spec['name']:9s} v={r['velocity_rms_mm_s']:.2f} mm/s "
                f"zone={r['zone']} health={r['health_index']:3d} findings={codes}",
                flush=True,
            )
        if not args.once:
            time.sleep(args.interval)
    for spec in ASSETS:
        h = call("GET", f"/api/v1/assets/{assets[spec['name']]['id']}/health")
        print(json.dumps({k: h[k] for k in ("asset", "status", "zone", "health_index", "trend")}))


if __name__ == "__main__":
    main()
