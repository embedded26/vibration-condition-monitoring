# Changelog

All notable changes are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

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

### Changed
- Containers of this project run without extra Linux rights, and their logs are limited to 50 MB each.
- `X-Request-ID` is kept only if it has at most 64 letters, digits, dots, dashes or underscores.
- The image and CI use Python 3.15.
- Zones follow ISO 20816-3, which replaced ISO 10816-3. The limits are the same.
- Rebuilding a baseline from readings that show a fault needs `accept_faults`.

### Fixed
- `./entry.sh setup` repeats an installation that was interrupted, and installs new package versions after an update.
- `./entry.sh simulate` and `./entry.sh demo` failed when the Python packages were not installed on the machine.
- Readings of a faulty or stopped machine no longer become its automatic baseline, which hid the
  fault from then on.
- Overall velocity of machines below 600 r/min starts at 2 Hz, so it includes their running speed.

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
