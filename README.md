# Vibration Condition Monitoring

[![CI](https://github.com/embedded26/vibration-condition-monitoring/actions/workflows/ci.yml/badge.svg)](https://github.com/embedded26/vibration-condition-monitoring/actions/workflows/ci.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/embedded26/vibration-condition-monitoring/badge)](https://scorecard.dev/viewer/?uri=github.com/embedded26/vibration-condition-monitoring)
![Python](https://img.shields.io/badge/python-3.11%2B-blue)
![License](https://img.shields.io/badge/license-MIT-green)

Predictive-maintenance backend for rotating machines. It receives raw **acceleration
waveforms**, extracts standard vibration features, classifies severity per **ISO 20816-3**,
diagnoses **unbalance, misalignment, looseness and bearing defects** (envelope analysis),
learns a per-machine **baseline** and projects **days until the alarm limit**.

## The problem

Unplanned failures of pumps, fans and motors stop production. Monthly route-based checks
miss fast-developing faults, and simple overall thresholds on cheap sensors detect problems
late without saying *what* is wrong. Analysts cannot review spectra for hundreds of
machines by hand.

## Features

- Velocity RMS 10-1000 Hz via frequency-domain integration (mm/s)
- Crest factor, kurtosis, peak, RMS, dominant frequency
- 1x / 2x / 3x running-speed components
- Bearing defect frequencies (BPFO, BPFI, BSF, FTF) and **envelope spectrum** detection
- ISO 20816-3 zones A-D for machine group and foundation type
- Rule-based findings with severity and explanation
- Automatic commissioning baseline from fault-free readings only, one-sided anomaly score, 0-100 health index
- Trend fitting and **time-to-limit** estimate
- REST API with OpenAPI docs, PostgreSQL, Alembic migrations, Docker, CI

```mermaid
flowchart LR
    S[Sensor waveform] --> F[Features<br/>FFT, envelope]
    F --> Z[ISO 20816-3 zone]
    F --> R[Fault rules]
    F --> B[Baseline z-score]
    Z --> H[Health index + trend]
    B --> H
    R --> A[Findings]
```

## Quick start

```bash
git clone https://github.com/embedded26/vibration-condition-monitoring.git
cd vibration-condition-monitoring
./entry.sh up      # build and start db + api
./entry.sh demo    # 30 days of synthetic data for 3 machines
```

Example demo output:

```
pump-01   zone=D  findings=ISO_ZONE_D,UNBALANCE,ANOMALY
fan-02    zone=A  findings=BEARING_OUTER_RACE,ANOMALY
motor-03  zone=A  findings=-
```

API docs: http://localhost:8000/docs (key in `.env`).

## entry.sh

| Command | Description |
|---|---|
| `setup`, `build`, `up`, `down`, `logs`, `ps`, `health` | Environment and stack |
| `demo` | Post a 30-day demo history and print health |
| `simulate` | Stream synthetic sensor data continuously |
| `backup`, `restore` | Write the database to a file, or replace it with one |
| `dev`, `test`, `lint`, `format`, `lock` | Development |
| `clean` | Remove containers, stored data and caches |

## Documentation

See [docs/README.md](docs/README.md) for requirements, architecture, signal-processing
design, database, API, deployment, testing, security, runbook and ADRs.

## Tech stack

Python 3.15, NumPy, FastAPI, SQLAlchemy 2, Alembic, PostgreSQL 16, Docker, GitHub Actions,
pytest, ruff.

## License

MIT
