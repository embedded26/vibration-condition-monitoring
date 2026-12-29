# Requirements and Problem Statement

## Problem

Rotating equipment (pumps, fans, motors, compressors, gearboxes) causes a large share of
unplanned downtime in process and manufacturing plants. Typical situation today:

- **Route-based checks** with a handheld analyser happen monthly or quarterly, so faults
  that develop in weeks are missed.
- Data from **low-cost wireless vibration sensors** is collected but only compared with a
  single overall threshold, which detects problems late and gives no root cause.
- Analysts must manually inspect spectra to tell **unbalance, misalignment, looseness and
  bearing defects** apart, which does not scale to hundreds of machines.
- Maintenance planners have no estimate of **how much time is left** before a machine
  reaches an unacceptable vibration level.

## Goal

A backend service that receives raw acceleration waveforms, extracts standard
condition-monitoring features, classifies severity according to **ISO 20816-3**, diagnoses
common fault types, learns a per-machine **baseline** for anomaly detection and projects the
**time to the zone C/D limit** from the trend.

## Functional requirements

| ID | Requirement |
|---|---|
| FR-1 | Register assets with machine class (ISO group, foundation), running speed and optional bearing geometry. |
| FR-2 | Accept acceleration waveforms (g) with sample rate; validate length, values and limits. |
| FR-3 | Compute time-domain features: RMS, peak, crest factor, kurtosis. |
| FR-4 | Compute overall velocity RMS (10-1000 Hz, from 2 Hz below 600 r/min) in mm/s using frequency-domain integration. |
| FR-5 | Compute 1x, 2x, 3x running-speed amplitudes (velocity RMS). |
| FR-6 | Compute bearing defect frequencies (BPFO, BPFI, BSF, FTF) and envelope-spectrum amplitudes at BPFO/BPFI. |
| FR-7 | Classify the ISO 20816-3 zone (A-D), with the limits of the machine class or of the asset. |
| FR-8 | Diagnose unbalance, misalignment, looseness, outer/inner race defects and impacting. |
| FR-9 | Build a statistical baseline automatically from the first N readings without a known fault, or on demand. |
| FR-10 | Score anomalies against the baseline and combine with the zone into a 0-100 health index. |
| FR-11 | Fit a trend of overall velocity and estimate days until the C/D limit. |
| FR-12 | Store readings and findings; list, filter and acknowledge findings. |

## Non-functional requirements

| ID | Requirement |
|---|---|
| NFR-1 | Process a 10 240-sample window in under 50 ms on one CPU core. |
| NFR-2 | Raw waveforms are not stored by default (features only) to keep storage small. |
| NFR-3 | Analysis logic is deterministic and unit-tested against signals with known answers. |
| NFR-4 | API key authentication on all data endpoints; secrets only via environment. |
| NFR-5 | Containerised, with health checks, migrations and structured logs. |

## Out of scope

Sensor firmware, wireless gateways, order tracking with tachometer signals, gearbox mesh
analysis and machine-learning classifiers (the baseline approach is the documented first
step; see [ADR-0003](adr/0003-statistical-baseline-before-ml.md)).
