# Low-Level Design

## Package layout

```
src/condition_monitor/
├── main.py                 App factory, request logging, error handler
├── config.py               Settings
├── schemas.py              API models and validators
├── api/routes/             health.py, assets.py, findings.py
├── db/                     base.py, session.py, models.py
└── services/
    ├── signal.py           Feature extraction, bearing frequencies, envelope
    ├── iso20816.py         Zone limits and classification
    ├── diagnostics.py      Fault rules -> findings
    ├── baseline.py         Baseline statistics, anomaly score, health index
    ├── trend.py            Linear trend and time-to-limit
    ├── analysis.py         Orchestration and persistence
    └── synth.py            Synthetic waveforms with known faults (tests, simulator)
```

## Signal processing details

**Velocity RMS (ISO band 10-1000 Hz).** The acceleration waveform (converted to m/s²) is
transformed with a real FFT. Each bin in the band is divided by `j·2πf` (integration), and
the RMS is obtained from Parseval's theorem:

```
v_rms = sqrt( 2 / N² · Σ_band |A(f) / (2πf)|² ) · 1000   [mm/s]
```

Integration in the frequency domain avoids the drift that time-domain integration
produces with DC offsets.

**Shortest waveform.** The spectrum has one bin per `1 / duration` Hz, and a Hann peak is
four bins wide. A waveform must hold at least 10 shaft revolutions, or it is refused with a
422: below about 5 the orders merge, and pure unbalance is also reported as misalignment.

**Order amplitudes.** A Hann-windowed amplitude spectrum (corrected by the window's
coherent gain) is searched within ±2 bins of `k · shaft_hz`. The peak acceleration is
converted to velocity RMS: `a / (2πf) / √2`.

**Bearing frequencies.** With `r = d/D · cos(φ)`:

| Frequency | Formula |
|---|---|
| BPFO | n/2 · f_r · (1 − r) |
| BPFI | n/2 · f_r · (1 + r) |
| BSF | D/(2d) · f_r · (1 − r²) |
| FTF | f_r/2 · (1 − r) |

**Envelope analysis.** Bearing impacts excite high-frequency structural resonances. The
signal is band-passed (20-45 % of fs) by zeroing FFT bins, converted to its analytic
signal, and the magnitude (envelope) is analysed with an FFT. A peak at BPFO or BPFI more
than 4x the median envelope level is reported as a race defect.

## Diagnosis rules

| Code | Rule (velocity in mm/s, `BC` = B/C limit) | Severity |
|---|---|---|
| ISO_ZONE_C / D | Zone classification | warning / critical |
| UNBALANCE | 1x > 0.5·BC and 1x ≥ 2 × max(2x, 3x) | warning |
| MISALIGNMENT | 2x > 0.5·BC and 2x ≥ 0.5 × 1x | warning |
| LOOSENESS | 3x > 0.5·BC and 3x ≥ 0.5 × 1x | info |
| BEARING_OUTER_RACE / INNER_RACE | envelope peak > 4 × envelope median | warning, critical if kurtosis > 4 |
| IMPACTING | kurtosis > 6 and no bearing finding | warning |
| ANOMALY | max z-score ≥ threshold (default 3) | warning |

A finding clears when the latest `FINDING_CLEAR_READINGS` readings, ordered by their own
time, do not show its code. Readings below `BASELINE_MIN_VELOCITY_MM_S` are left out here and in
the trend, because a stopped machine or a dead sensor shows no fault either. If the fault returns, a new finding is raised.

## Baseline and health index

```mermaid
stateDiagram-v2
    [*] --> Commissioning: asset created
    Commissioning --> Baselined: N usable readings (auto)
    Baselined --> Baselined: POST /baseline (after maintenance)
```

A reading is usable if it is in zone A or B, has no fault finding and is not from a stopped
machine. Otherwise a machine that is faulty from the start would never raise an anomaly.

For each of velocity RMS, acceleration RMS, kurtosis and crest factor, mean and standard
deviation are stored (std floored at 5 % of the mean). The anomaly score is the largest
**one-sided** z-score, so improvements never alarm. The health index starts from the zone
(A=100, B=85, C=50, D=15) and subtracts up to 40 points for anomaly.

## Trend

Least-squares fit of velocity RMS over the last 30 readings (time in days). If the slope is
positive, `days_to_limit = (C/D limit − latest value) / slope`, never negative.
