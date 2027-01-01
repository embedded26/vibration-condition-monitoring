# Changelog

All notable changes are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

### Fixed
- A dead sensor or a stopped machine no longer clears an alarm or counts as healthy. Three readings
  of zeros turned a zone D alarm into `ok` with a health index of 100.
- A machine whose readings stopped long ago is no longer `ok`. See `READING_MAX_AGE_DAYS`.
- A reading sent twice with the same `ts` is stored once. Repeats of one good reading cleared an alarm.
- `entry.sh` and the container start in a clone on Windows. Git changed the line endings of the scripts.

### Added
- `last_reading_at` and `status_note` in the health response.

### Changed
- Python 3.12 is the minimum now. NumPy no longer supports 3.11, and that stopped the automatic updates. The
  container image is not affected.
- `status` can be `no_data` for a machine that has readings. `zone`, `health_index` and
  `anomaly_score` are then null.
- `READING_MAX_AGE_DAYS` is 35 by default. Raise it if you measure less often.

### Security
- The [OpenSSF Scorecard](https://scorecard.dev) rates the protection of this repository every week, and the README shows the result.
- The base image is pinned by its digest, so a build always starts from the same image. Dependabot updates it.

## [3.0.0] - 2026-12-30

### Added
- CI sends simulated readings of three machines to the running service and expects their faults to
  be found.
- `/metrics` in the Prometheus format, with the API key. Requests that crash are now logged and counted.
- CI scans the image for known vulnerabilities, checks the code for security mistakes and fails if test
  coverage drops. A release needs matching versions and a changelog section, and its image has a
  parts list (SBOM) and a build record.
- `./entry.sh backup` and `restore`, tested in CI.
- `zone_limits_mm_s` sets the zone limits of a single asset, for machines whose class does not
  suit them, such as those of 15 kW or less.
- `baseline_note` in the health response says why an asset has no baseline yet.
- A release workflow that builds and signs everything for a version and leaves a draft, which a person reads and publishes. It can be rehearsed.
- CodeQL and a check of new dependencies on every pull request.
- Issue forms, and release notes in `docs/releases/`.

### Changed
- Containers of this project run without extra Linux rights, and their logs are limited to 50 MB each.
- `X-Request-ID` is kept only if it has at most 64 letters, digits, dots, dashes or underscores.
- The image and CI use Python 3.15.
- Zones follow ISO 20816-3, which replaced ISO 10816-3. The limits are the same.
- Rebuilding a baseline from readings that show a fault needs `accept_faults`.
- A reading more than 5 minutes in the future is refused. It would hide the real condition.
- Limits: shaft speed from 0.01 Hz, sample rate from 1 Hz, bearing sizes from 0.001 mm to 100 m, samples up
  to 1,000,000 g.

### Fixed
- `./entry.sh setup` repeats an installation that was interrupted, and installs new package versions after an update.
- `./entry.sh simulate` and `./entry.sh demo` failed when the Python packages were not installed on the machine.
- Readings of a faulty or stopped machine no longer become its automatic baseline, which hid the
  fault from then on.
- Overall velocity of machines below 600 r/min starts at 2 Hz, so it includes their running speed.
- Another `API_PORT` in `.env` moved the port inside the container too, so nothing answered.
- Input that the service cannot use gets a clear 401, 413 or 422 instead of a 500: ids above 32 bits,
  text with NUL characters, NaN and infinity, API keys that are not ASCII.
- The size of a request body is limited before the key is checked.
- A database host that vanished is noticed after 15 seconds, also on an open connection.
- A reading with an absurd speed or amplitude, or from a silent sensor, gave a 500 or features that are not numbers.
  An infinite bearing size was stored and then broke the list of assets.

## [0.1.0] - 2026-12-28
First tagged release.

### Added
- `FINDING_CLEAR_READINGS` sets how many readings clear a finding, and `GET /api/v1/findings` has a `cleared` filter.

### Changed
- Dependencies are locked with hashes, and the image is built on Python 3.13.
- CI also runs the tests and migrations on PostgreSQL, checks types and audits dependencies.
- Workflow actions are pinned to commits, and dependency updates arrive grouped.

### Fixed
- Waveforms with fewer than 10 shaft revolutions, or a sample rate that misses 3x running speed, are refused instead of misread.
- Findings clear after 3 readings without them, so a repaired asset leaves the alarm state.
- Creation timestamps are NOT NULL in the database, as the models already declared.

### Removed
- The Dependabot auto-merge workflow, which never started and held write access.

### Security
- The service no longer starts with a missing or placeholder `API_KEY`.
