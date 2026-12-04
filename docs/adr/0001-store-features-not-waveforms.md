# ADR-0001: Store extracted features instead of raw waveforms

- Status: Accepted
- Date: 2026-12-01

## Context
A waveform is 10-80 kB; features are about 1 kB. Most decisions use features and trends.

## Decision
Persist the feature set, zone, health index and findings per reading. Raw samples are
discarded after analysis.

## Consequences
- ~50x less storage, fast queries.
- Re-analysis with new algorithms is not possible for old data. If needed, add object
  storage (S3/MinIO) for raw windows of readings with critical findings only.
