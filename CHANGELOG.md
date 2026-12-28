# Changelog

All notable changes are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/) and the project uses
[Semantic Versioning](https://semver.org/).

## [Unreleased]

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
