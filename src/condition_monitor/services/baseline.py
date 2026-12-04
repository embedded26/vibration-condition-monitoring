"""Per-asset statistical baseline and anomaly scoring."""

import math
from dataclasses import dataclass

BASELINE_FEATURES = ("velocity_rms_mm_s", "accel_rms_g", "kurtosis", "crest_factor")


@dataclass
class Baseline:
    mean: dict[str, float]
    std: dict[str, float]
    samples: int


def build_baseline(rows: list[dict[str, float]]) -> Baseline:
    if len(rows) < 2:
        raise ValueError("need at least two readings to build a baseline")
    mean, std = {}, {}
    for key in BASELINE_FEATURES:
        values = [r[key] for r in rows]
        m = sum(values) / len(values)
        var = sum((v - m) ** 2 for v in values) / (len(values) - 1)
        mean[key] = m
        # floor at 5 % of the mean so very stable baselines do not over-alarm
        std[key] = max(math.sqrt(var), abs(m) * 0.05, 1e-9)
    return Baseline(mean, std, len(rows))


def anomaly_score(features: dict[str, float], baseline: Baseline) -> float:
    """Largest absolute z-score across baseline features (one-sided: increases only)."""
    return max(
        max(0.0, (features[k] - baseline.mean[k]) / baseline.std[k]) for k in BASELINE_FEATURES
    )


def health_index(zone: str, score: float | None, threshold: float) -> int:
    """0 (failed) .. 100 (healthy) combining ISO zone and anomaly score."""
    base = {"A": 100, "B": 85, "C": 50, "D": 15}[zone]
    if score is None:
        return base
    penalty = min(40.0, max(0.0, score - 1) / threshold * 20)
    return max(0, int(round(base - penalty)))
