# ADR-0002: Transparent rule-based diagnosis

- Status: Accepted
- Date: 2026-12-01

## Context
Maintenance teams must trust and verify diagnoses. Labelled fault data is rarely available
when a system is first deployed.

## Decision
Use explicit rules based on established vibration-analysis practice (order ratios,
envelope peaks at bearing frequencies, kurtosis) and ISO 10816-3 zones. Every finding has
a code and a human-readable reason.

## Consequences
- Explainable and testable from day one, no training data needed.
- Thresholds may need tuning per machine type; they are centralised in `diagnostics.py`.
