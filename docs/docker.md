# Docker and Environment Setup

## Quick start

```bash
./entry.sh up         # .env with random secrets, build, start db + api
./entry.sh demo       # posts 30 days of synthetic history for 3 machines and prints health
```

To stream data continuously, start the simulator profile:

```bash
docker compose --profile demo up -d sensor-sim
./entry.sh logs sensor-sim
```

## Image

Multi-stage build on `python:3.15-slim`, dependencies in `/opt/venv`, non-root user,
`HEALTHCHECK` on `/health/live`. The entrypoint runs `alembic upgrade head` before starting
Uvicorn.

## Services

| Service | Purpose | Notes |
|---|---|---|
| db | PostgreSQL 16 | `pg_isready` health check, named volume |
| api | Analysis API on :8000 | Starts after db is healthy |
| sensor-sim | Synthetic sensors | Only with `--profile demo` |

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `API_KEY` | – | Required in `X-API-Key` |
| `API_PORT` | 8000 | Host port |
| `DATABASE_URL` | set by compose | SQLAlchemy URL |
| `POSTGRES_USER/PASSWORD/DB` | – | Database credentials |
| `LOG_LEVEL` | INFO | Log verbosity |
| `BASELINE_SAMPLES` | 10 | Readings used for the automatic baseline |
| `BASELINE_MIN_VELOCITY_MM_S` | 0.05 | Readings below this count as a stopped machine or a dead sensor. They are left out of baselines and trends and clear no finding |
| `ANOMALY_Z_THRESHOLD` | 3.0 | z-score that creates an ANOMALY finding |
| `MAX_WINDOW_SAMPLES` | 65536 | Upper bound on waveform length |
| `FINDING_CLEAR_READINGS` | 3 | Consecutive readings without a finding before it clears |
| `READING_MAX_AGE_DAYS` | 35 | Without a newer reading the status is `no_data`. Set it above your measuring interval, 0 switches it off |
| `TREND_WINDOW` | 30 | Readings used for trend fitting |
| `SIM_INTERVAL_S` | 5 | Simulator posting interval |
