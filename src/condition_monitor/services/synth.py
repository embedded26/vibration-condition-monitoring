"""Synthetic vibration waveforms with known fault signatures.

Used by the sensor simulator and by tests. Amplitudes are given as velocity RMS in mm/s
for shaft orders, which is how analysts usually reason about them.
"""

import math

import numpy as np

from condition_monitor.services.signal import G


def order_component(t: np.ndarray, freq: float, vel_rms_mm_s: float, phase: float = 0.0):
    """Acceleration (g) of a sinusoid whose velocity RMS is `vel_rms_mm_s` at `freq`."""
    vel_peak = vel_rms_mm_s / 1000 * math.sqrt(2)
    acc_peak = vel_peak * 2 * math.pi * freq / G
    return acc_peak * np.sin(2 * math.pi * freq * t + phase)


def bearing_impacts(t: np.ndarray, fs: float, defect_hz: float, resonance_hz: float, amp_g: float):
    """Decaying resonance bursts repeating at the defect frequency (outer/inner race)."""
    out = np.zeros_like(t)
    period = 1 / defect_hz
    decay = 800.0
    for start in np.arange(0, t[-1], period):
        mask = t >= start
        tau = t[mask] - start
        out[mask] += amp_g * np.exp(-decay * tau) * np.sin(2 * math.pi * resonance_hz * tau)
    return out


def waveform(
    fs: float = 10_240,
    seconds: float = 1.0,
    shaft_hz: float = 24.75,
    one_x: float = 0.8,
    two_x: float = 0.3,
    three_x: float = 0.1,
    bpfo_hz: float | None = None,
    bearing_amp_g: float = 0.0,
    noise_g: float = 0.02,
    seed: int | None = None,
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    t = np.arange(int(fs * seconds)) / fs
    x = (
        order_component(t, shaft_hz, one_x, 0.3)
        + order_component(t, 2 * shaft_hz, two_x, 1.1)
        + order_component(t, 3 * shaft_hz, three_x, 2.0)
        + rng.normal(0, noise_g, t.size)
    )
    if bpfo_hz and bearing_amp_g > 0:
        x += bearing_impacts(t, fs, bpfo_hz, resonance_hz=fs * 0.32, amp_g=bearing_amp_g)
    return x
