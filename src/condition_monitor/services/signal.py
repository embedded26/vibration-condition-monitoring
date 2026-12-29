"""Vibration signal processing.

All functions take an acceleration time waveform in g and the sample rate in Hz.
Conventions follow common condition-monitoring practice:
  * Overall velocity is the RMS of the band 10-1000 Hz in mm/s (ISO 20816-3). The band starts
    at 2 Hz for machines below 600 r/min.
  * Order amplitudes (1x, 2x, 3x running speed) are reported as velocity RMS in mm/s.
  * Bearing faults are detected with envelope analysis (demodulation) around a
    high-frequency band, then checking the envelope spectrum at the defect frequencies.
"""

from __future__ import annotations

import math
from dataclasses import asdict, dataclass

import numpy as np

from condition_monitor.services.iso20816 import frequency_band

G = 9.80665  # m/s^2 per g

# Shortest usable waveform, in shaft revolutions. With fewer than about 5, the 1x, 2x and 3x
# peaks merge and one peak is reported as several faults. At 10 the overall velocity of a
# running-speed tone is also within about 8 %, whatever its phase.
MIN_REVOLUTIONS = 10

MAX_G = 1e6  # more than any accelerometer can measure
SILENCE_G = 1e-12  # less than any can resolve


@dataclass(frozen=True)
class BearingGeometry:
    rolling_elements: int
    ball_diameter_mm: float
    pitch_diameter_mm: float
    contact_angle_deg: float = 0.0


@dataclass(frozen=True)
class BearingFrequencies:
    bpfo: float  # ball pass frequency, outer race
    bpfi: float  # ball pass frequency, inner race
    bsf: float  # ball spin frequency
    ftf: float  # fundamental train (cage) frequency


def bearing_frequencies(geom: BearingGeometry, shaft_hz: float) -> BearingFrequencies:
    ratio = (
        geom.ball_diameter_mm
        / geom.pitch_diameter_mm
        * math.cos(math.radians(geom.contact_angle_deg))
    )
    n = geom.rolling_elements
    return BearingFrequencies(
        bpfo=n / 2 * shaft_hz * (1 - ratio),
        bpfi=n / 2 * shaft_hz * (1 + ratio),
        bsf=geom.pitch_diameter_mm / (2 * geom.ball_diameter_mm) * shaft_hz * (1 - ratio**2),
        ftf=shaft_hz / 2 * (1 - ratio),
    )


@dataclass
class Features:
    accel_rms_g: float
    accel_peak_g: float
    crest_factor: float
    kurtosis: float
    velocity_rms_mm_s: float
    dominant_freq_hz: float
    order_1x_mm_s: float
    order_2x_mm_s: float
    order_3x_mm_s: float
    envelope_bpfo: float
    envelope_bpfi: float
    envelope_noise: float

    def as_dict(self) -> dict[str, float]:
        return {k: round(float(v), 6) for k, v in asdict(self).items()}


class SignalError(ValueError):
    pass


def _validate(signal: np.ndarray, fs: float) -> None:
    if signal.ndim != 1 or signal.size < 256:
        raise SignalError("waveform must be 1-D with at least 256 samples")
    if fs <= 0:
        raise SignalError("sample rate must be positive")
    if not np.all(np.isfinite(signal)):
        raise SignalError("waveform contains NaN or infinite values")
    if np.max(np.abs(signal)) > MAX_G:
        raise SignalError(f"waveform exceeds {MAX_G:g} g, check the unit")


def _require_resolution(samples: int, fs: float, shaft_hz: float) -> None:
    """Reject waveforms that cannot tell the shaft orders apart."""
    if samples / fs * shaft_hz < MIN_REVOLUTIONS:
        needed = math.ceil(MIN_REVOLUTIONS / shaft_hz * fs)
        raise SignalError(
            f"waveform too short: {MIN_REVOLUTIONS} revolutions at {shaft_hz:g} Hz need "
            f"{needed} samples at this sample rate"
        )
    if fs <= 2 * 3 * shaft_hz:
        raise SignalError(
            f"sample rate too low: 3x running speed needs more than {6 * shaft_hz:g} Hz"
        )


def _amplitude_spectrum(x: np.ndarray, fs: float) -> tuple[np.ndarray, np.ndarray]:
    """Single-sided peak amplitude spectrum with Hann window (amplitude corrected)."""
    window = np.hanning(x.size)
    spec = np.abs(np.fft.rfft(x * window)) * 2 / window.sum()
    freqs = np.fft.rfftfreq(x.size, 1 / fs)
    return freqs, spec


def _peak_near(freqs: np.ndarray, spec: np.ndarray, target: float, tol_bins: int = 2) -> float:
    if target <= 0 or target >= freqs[-1]:
        return 0.0
    idx = int(round(target / (freqs[1] - freqs[0])))
    lo, hi = max(0, idx - tol_bins), min(spec.size, idx + tol_bins + 1)
    return float(spec[lo:hi].max())


def velocity_rms(accel_g: np.ndarray, fs: float, band: tuple[float, float] = (10, 1000)) -> float:
    """Band-limited velocity RMS in mm/s via frequency-domain integration (Parseval)."""
    x = (accel_g - accel_g.mean()) * G
    n = x.size
    spec = np.fft.rfft(x)
    freqs = np.fft.rfftfreq(n, 1 / fs)
    mask = (freqs >= band[0]) & (freqs <= min(band[1], fs / 2))
    vel = spec[mask] / (2j * np.pi * freqs[mask])
    power = 2 * np.sum(np.abs(vel) ** 2) / n**2
    return float(math.sqrt(power) * 1000)


def envelope_spectrum(
    accel_g: np.ndarray, fs: float, band: tuple[float, float]
) -> tuple[np.ndarray, np.ndarray]:
    """Band-pass (FFT mask) -> analytic signal -> envelope -> amplitude spectrum."""
    x = accel_g - accel_g.mean()
    n = x.size
    spec = np.fft.fft(x)
    freqs = np.fft.fftfreq(n, 1 / fs)
    # Analytic signal of the band-passed waveform: keep positive band, double it.
    h = np.zeros(n)
    h[(freqs >= band[0]) & (freqs <= band[1])] = 2.0
    envelope = np.abs(np.fft.ifft(spec * h))
    return _amplitude_spectrum(envelope - envelope.mean(), fs)


def extract_features(
    accel_g: list[float] | np.ndarray,
    fs: float,
    shaft_hz: float,
    bearing: BearingFrequencies | None = None,
) -> Features:
    x = np.asarray(accel_g, dtype=float)
    _validate(x, fs)
    _require_resolution(x.size, fs, shaft_hz)
    xc = x - x.mean()

    rms = float(np.sqrt(np.mean(xc**2)))
    peak = float(np.max(np.abs(xc)))
    std = float(xc.std())
    kurt = float(np.mean(xc**4) / std**4) if std > SILENCE_G else 0.0

    freqs, spec = _amplitude_spectrum(xc, fs)
    dominant = float(freqs[1:][np.argmax(spec[1:])]) if spec.size > 1 else 0.0

    def order_vel(k: int) -> float:
        f = k * shaft_hz
        a_peak = _peak_near(freqs, spec, f)
        return a_peak * G / (2 * math.pi * f) * 1000 / math.sqrt(2) if f > 0 else 0.0

    env_bpfo = env_bpfi = env_noise = 0.0
    if bearing is not None:
        band = (fs * 0.2, fs * 0.45)  # high-frequency resonance band
        ef, es = envelope_spectrum(x, fs, band)
        env_bpfo = _peak_near(ef, es, bearing.bpfo)
        env_bpfi = _peak_near(ef, es, bearing.bpfi)
        sel = (ef > 5) & (ef < min(fs / 2, 5 * max(bearing.bpfi, 1.0)))
        env_noise = float(np.median(es[sel])) if sel.any() else 0.0

    return Features(
        accel_rms_g=rms,
        accel_peak_g=peak,
        crest_factor=peak / rms if rms > SILENCE_G else 0.0,
        kurtosis=kurt,
        velocity_rms_mm_s=velocity_rms(x, fs, frequency_band(shaft_hz)),
        dominant_freq_hz=dominant,
        order_1x_mm_s=order_vel(1),
        order_2x_mm_s=order_vel(2),
        order_3x_mm_s=order_vel(3),
        envelope_bpfo=env_bpfo,
        envelope_bpfi=env_bpfi,
        envelope_noise=env_noise,
    )
