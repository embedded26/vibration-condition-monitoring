# Deployment and Infrastructure

```mermaid
flowchart LR
    sensors[Sensors / gateways] -- HTTPS --> proxy[Reverse proxy TLS]
    proxy --> api1[api replica 1]
    proxy --> api2[api replica 2]
    api1 --> db[(PostgreSQL)]
    api2 --> db
    db --> backup[(Nightly backup)]
```

## Production steps

1. `./entry.sh setup`; set `APP_ENV=production`, strong `API_KEY`, database password.
2. Run behind a TLS reverse proxy; do not publish port 8000 directly.
3. `./entry.sh up` and `./entry.sh health`.
4. Create assets with correct machine class and bearing data (from the bearing datasheet).
5. Let each asset collect its commissioning readings (default 10) while it is known to be
   in good condition. Readings with a detected fault are left out, but a fault that no rule
   detects would be learned as normal.
6. Schedule backups, see below.

## Backups

```bash
./entry.sh backup                # writes the database to backups/<time>.dump
./entry.sh restore <file>        # stops the services, loads the file, starts them again
```

Run `backup` from cron and copy the files to another machine, together with `.env`: it holds the
passwords, and the backup does not. `restore` keeps the data it replaces in a second database and says
how to delete it. If the backup cannot be loaded, the current database stays as it is, and `./entry.sh up` starts the services
again. CI runs both commands on every change.

## Scaling

The API is stateless, so add replicas behind the proxy. Each analysis is CPU-bound but
short (milliseconds); one core handles roughly 100+ readings per second for 1 s windows.
For very large fleets, put a message queue between ingestion and `AnalysisService`.

## Releases

CI builds the image and validates compose on every push; tags `vX.Y.Z` publish to GHCR.

## Upgrades and rollback

`git pull && ./entry.sh up` (migrations run at start). Roll back by deploying the previous
image and `alembic downgrade` if a migration was included.
