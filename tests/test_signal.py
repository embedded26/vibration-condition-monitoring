import math

import numpy as np
import pytest

from condition_monitor.services.signal import (
    MIN_REVOLUTIONS,
    BearingGeometry,
    G,
    SignalError,
    bearing_frequencies,
    extract_features,
    velocity_rms,
)
from condition_monitor.services.synth import order_component, waveform

FS = 10_240


def test_velocity_rms_of_pure_tone_matches_definition():
    t = np.arange(FS) / FS
    x = order_component(t, 50.0, 3.0)  # 3 mm/s RMS at 50 Hz
    assert velocity_rms(x, FS) == pytest.approx(3.0, rel=0.01)


def test_velocity_rms_excludes_out_of_band():
    t = np.arange(FS) / FS
    x = order_component(t, 5.0, 3.0)  # below 10 Hz band
    assert velocity_rms(x, FS) < 0.1


def test_accel_rms_and_crest_factor_of_sine():
    t = np.arange(FS) / FS
    x = 1.0 * np.sin(2 * math.pi * 100 * t)
    f = extract_features(x, FS, shaft_hz=25)
    assert f.accel_rms_g == pytest.approx(1 / math.sqrt(2), rel=1e-3)
    assert f.crest_factor == pytest.approx(math.sqrt(2), rel=1e-2)
    assert f.kurtosis == pytest.approx(1.5, rel=1e-2)  # sine kurtosis
    assert f.dominant_freq_hz == pytest.approx(100, abs=1)


def test_order_amplitudes():
    x = waveform(fs=FS, shaft_hz=25, one_x=4.0, two_x=1.0, three_x=0.5, noise_g=0.0, seed=0)
    f = extract_features(x, FS, shaft_hz=25)
    assert f.order_1x_mm_s == pytest.approx(4.0, rel=0.03)
    assert f.order_2x_mm_s == pytest.approx(1.0, rel=0.03)
    assert f.order_3x_mm_s == pytest.approx(0.5, rel=0.05)


def test_bearing_frequencies_known_geometry():
    # 6205-type geometry at 1500 rpm
    bf = bearing_frequencies(BearingGeometry(9, 7.94, 39.04, 0), 25.0)
    assert bf.bpfo == pytest.approx(89.6, abs=0.2)
    assert bf.bpfi == pytest.approx(135.4, abs=0.2)
    assert bf.ftf == pytest.approx(9.96, abs=0.05)
    assert bf.bpfo + bf.bpfi == pytest.approx(9 * 25.0)


def test_envelope_detects_outer_race_impacts():
    bf = bearing_frequencies(BearingGeometry(9, 7.94, 39.04), 24.75)
    healthy = extract_features(waveform(seed=1), FS, 24.75, bf)
    faulty = extract_features(waveform(bpfo_hz=bf.bpfo, bearing_amp_g=0.8, seed=1), FS, 24.75, bf)
    assert faulty.envelope_bpfo > 4 * faulty.envelope_noise
    assert healthy.envelope_bpfo < 4 * healthy.envelope_noise
    assert faulty.kurtosis > healthy.kurtosis


@pytest.mark.parametrize(
    "bad,fs",
    [(np.zeros(10), FS), (np.zeros((300, 2)), FS), (np.full(300, np.nan), FS), (np.zeros(300), 0)],
)
def test_validation(bad, fs):
    with pytest.raises(SignalError):
        extract_features(bad, fs, 25)


def test_short_waveform_is_refused_instead_of_misread():
    # 256 samples at 10240 Hz hold 0.6 revolutions: 1x, 2x and 3x fall into the same bins.
    x = waveform(fs=FS, seconds=256 / FS, one_x=4.0, two_x=0.0, three_x=0.0, noise_g=0.0)
    with pytest.raises(SignalError, match="10 revolutions at 24.75 Hz need 4138 samples"):
        extract_features(x, FS, shaft_hz=24.75)


@pytest.mark.parametrize("phase", np.linspace(0, math.pi, 8, endpoint=False))
@pytest.mark.parametrize("shaft_hz", [11.0, 24.75, 49.6])
def test_shortest_accepted_waveform_keeps_orders_apart(shaft_hz, phase):
    t = np.arange(math.ceil(MIN_REVOLUTIONS / shaft_hz * FS)) / FS
    f = extract_features(order_component(t, shaft_hz, 4.0, phase), FS, shaft_hz)
    assert f.velocity_rms_mm_s == pytest.approx(4.0, rel=0.1)
    assert f.order_2x_mm_s < 0.05 and f.order_3x_mm_s < 0.05


def test_sample_rate_must_cover_third_order():
    with pytest.raises(SignalError, match="sample rate too low"):
        extract_features(np.zeros(4096), 2000, shaft_hz=400)


def test_g_constant():
    assert G == pytest.approx(9.80665)
