# Operations Runbook

```bash
./entry.sh ps && ./entry.sh health && ./entry.sh logs api
```

## Troubleshooting

| Symptom | Cause | Action |
|---|---|---|
| 422 "waveform must be 1-D with at least 256 samples" | Window too short | Send ≥ 256 samples (1 s at ≥ 2.5 kHz recommended) |
| 422 "waveform too short: 10 revolutions …" | Too few shaft revolutions to separate 1x, 2x and 3x | Send the number of samples named in the message, or lower the sample rate; for very slow shafts raise `MAX_WINDOW_SAMPLES` |
| Alarm stays after a repair | Findings clear after 3 readings without them | Send new readings, or acknowledge the findings |
| Velocity looks 1000x off | Sensor sends m/s² or mg instead of g | Convert to g on the gateway |
| 1x/2x amplitudes near zero but overall high | Wrong `shaft_hz` | Send measured speed in `shaft_hz` with each reading (VFD-driven machines) |
| No bearing findings ever | No bearing geometry or sample rate too low | Add geometry; use fs ≥ 10 kHz so the resonance band is captured |
| Many ANOMALY findings after maintenance | Baseline reflects old condition | `POST /api/v1/assets/{id}/baseline` with recent healthy readings |
| `baseline_ready` stays false | `baseline_note` in the health response counts the readings that show a fault or a stopped machine | Repair the machine, or rebuild the baseline with `accept_faults` if this is its normal state |
| `days_to_zone_d` very large or null | Flat or improving trend | Expected; null means not increasing |
| `/health/ready` 503 | Database down | `./entry.sh logs db`, check credentials |

## Procedures

- **After repair/overhaul:** findings clear by themselves after 3 healthy readings; collect ~10 readings, rebuild baseline.
- **Change machine class:** `PUT /api/v1/assets/{id}`; zones apply to new readings.
- **Reset demo:** `./entry.sh clean`.
