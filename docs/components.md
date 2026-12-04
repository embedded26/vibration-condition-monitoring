# Components and Modules

```mermaid
flowchart LR
    routes --> schemas
    routes --> analysis
    analysis --> signal
    analysis --> diagnostics
    analysis --> baseline
    analysis --> trend
    analysis --> models
    diagnostics --> iso10816
    diagnostics --> signal
    synth --> signal
```

| Module | Pure? | Responsibility |
|---|---|---|
| `services.signal` | yes | NumPy feature extraction, bearing kinematics, envelope spectrum |
| `services.iso10816` | yes | Zone limits table and lookup |
| `services.diagnostics` | yes | Features → zone + list of findings |
| `services.baseline` | yes | Baseline stats, one-sided z-score, health index |
| `services.trend` | yes | Least-squares slope and time to limit |
| `services.synth` | yes | Waveform generator with configurable fault signatures |
| `services.analysis` | no | Orchestrates the above, reads/writes the database |
| `api.routes.assets` | no | Asset CRUD, readings, health, baseline |
| `api.routes.findings` | no | Finding queries and acknowledgement |
| `scripts/sensor_simulator.py` | no | Demo client posting synthetic data |

All numerical logic lives in pure modules so it can be verified with signals whose correct
answer is known analytically (see [testing.md](testing.md)).
