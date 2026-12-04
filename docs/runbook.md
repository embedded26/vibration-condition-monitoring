# Operations Runbook

```bash
./entry.sh ps && ./entry.sh health && ./entry.sh logs api
```

## Troubleshooting

| Symptom | Cause | Action |
|---|---|---|
| 422 "waveform must be 1-D with at least 256 samples" | Window too short | Send ≥ 256 samples (1 s at ≥ 2.5 kHz recommended) |
| Velocity looks 1000x off | Sensor sends m/s² or mg instead of g | Convert to g on the gateway |
| 1x/2x amplitudes near zero but overall high | Wrong `shaft_hz` | Send measured speed in `shaft_hz` with each reading (VFD-driven machines) |
| No bearing findings ever | No bearing geometry or sample rate too low | Add geometry; use fs ≥ 10 kHz so the resonance band is captured |
| Many ANOMALY findings after maintenance | Baseline reflects old condition | `POST /api/v1/assets/{id}/baseline` with recent healthy readings |
| `days_to_zone_d` very large or null | Flat or improving trend | Expected; null means not increasing |
| `/health/ready` 503 | Database down | `./entry.sh logs db`, check credentials |

## Procedures

- **After repair/overhaul:** acknowledge findings, collect ~10 readings, rebuild baseline.
- **Change machine class:** `PUT /api/v1/assets/{id}`; zones apply to new readings.
- **Reset demo:** `./entry.sh clean`.
