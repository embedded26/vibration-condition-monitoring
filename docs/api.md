# API Reference

OpenAPI UI: `/docs`. All `/api/v1/*` routes need the `X-API-Key` header.

| Method | Path | Description |
|---|---|---|
| GET | `/health/live`, `/health/ready` | Liveness / readiness |
| GET/POST | `/api/v1/assets` | List / create assets |
| GET/PUT/DELETE | `/api/v1/assets/{id}` | Read / update / delete asset |
| GET | `/api/v1/assets/{id}/bearing-frequencies?shaft_hz=` | BPFO, BPFI, BSF, FTF |
| POST | `/api/v1/assets/{id}/readings` | Submit a waveform for analysis |
| GET | `/api/v1/assets/{id}/readings?limit=` | Recent readings with findings |
| GET | `/api/v1/assets/{id}/health` | Status, zone, health index, open findings, trend |
| POST | `/api/v1/assets/{id}/baseline` | Rebuild baseline from the last N readings |
| GET | `/api/v1/findings?severity&acknowledged&cleared&asset_id` | List findings |
| POST | `/api/v1/findings/{id}/ack` | Acknowledge finding |

## Create an asset

```bash
curl -X POST localhost:8000/api/v1/assets -H "X-API-Key: $API_KEY" \
  -H "Content-Type: application/json" -d '{
    "name": "pump-01", "location": "Line 1", "shaft_hz": 24.75,
    "machine_group": "group2", "foundation": "rigid",
    "bearing_elements": 9, "bearing_ball_mm": 7.94, "bearing_pitch_mm": 39.04 }'
```

## Submit a reading

```json
POST /api/v1/assets/1/readings
{
  "sample_rate_hz": 10240,
  "samples": [0.012, -0.004, ...],
  "shaft_hz": 24.8,
  "ts": "2026-12-01T10:00:00Z"
}
```

Response (abridged):

```json
{
  "id": 31, "zone": "C", "health_index": 38, "velocity_rms_mm_s": 3.21,
  "anomaly_score": 8.4,
  "features": {"order_1x_mm_s": 3.05, "order_2x_mm_s": 0.26, "kurtosis": 1.9, "...": 0},
  "findings": [
    {"code": "ISO_ZONE_C", "severity": "warning", "message": "..."},
    {"code": "UNBALANCE", "severity": "warning", "message": "..."},
    {"code": "ANOMALY", "severity": "warning", "message": "..."}
  ]
}
```

## Health

```json
GET /api/v1/assets/1/health
{
  "asset": "pump-01", "status": "watch", "zone": "C", "health_index": 38,
  "velocity_rms_mm_s": 3.21, "baseline_ready": true,
  "trend": {"slope_mm_s_per_day": 0.15, "days_to_zone_d": 8.6, "points": 30},
  "zone_limits_mm_s": {"A/B": 1.4, "B/C": 2.8, "C/D": 4.5},
  "open_findings": [ ... ]
}
```

Open findings are neither acknowledged nor cleared. A finding clears, and gets a
`cleared_at`, once the latest `FINDING_CLEAR_READINGS` readings (default 3) of the asset no
longer show its code. Cleared findings stay in `GET /api/v1/findings`.

## Validation

| Field | Rule |
|---|---|
| `samples` | ≥ 256 values, finite, ≤ `MAX_WINDOW_SAMPLES` |
| waveform length | ≥ 10 shaft revolutions: `samples / sample_rate_hz × shaft_hz ≥ 10` |
| `sample_rate_hz` | 0 < fs ≤ 200 000, and above 6 × `shaft_hz` |
| `shaft_hz` | 0 < f ≤ 1000 |
| Bearing fields | all three or none; ball diameter < pitch diameter |
| `machine_group` | `group1` (300 kW-50 MW) or `group2` (15-300 kW) |
| `foundation` | `rigid` or `flexible` |

Errors: 401 (auth), 404 (not found), 409 (duplicate name, no bearing geometry, baseline
with too few readings), 422 (validation or invalid signal).
