# ADR-0003: Statistical baseline before machine learning

- Status: Accepted
- Date: 2026-12-01

## Context
Each machine behaves differently even within the same ISO class; a fixed threshold misses
early changes.

## Decision
Learn per-asset mean and standard deviation of key features during commissioning and
score new readings with a one-sided z-score.

## Alternatives
Isolation Forest or autoencoders need more data and are harder to explain. They can be
added later behind the same `anomaly_score` interface.

## Consequences
Detects relative change early with very little data; requires re-baselining after
maintenance that changes the machine's normal behaviour.

## Update 2026-12-29
The automatic baseline takes only readings without a detected fault. A fault that no rule detects
is still learned as normal, so commissioning readings should come from a machine that is known to
be in good condition.
