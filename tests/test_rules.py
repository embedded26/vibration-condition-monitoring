from datetime import UTC, datetime, timedelta

import pytest

from condition_monitor.services import iso20816
from condition_monitor.services.baseline import anomaly_score, build_baseline, health_index
from condition_monitor.services.diagnostics import diagnose
from condition_monitor.services.signal import BearingGeometry, bearing_frequencies, extract_features
from condition_monitor.services.synth import waveform
from condition_monitor.services.trend import linear_trend

FS = 10_240


@pytest.mark.parametrize(
    "v,expected", [(1.0, "A"), (1.4, "B"), (2.79, "B"), (2.8, "C"), (4.5, "D"), (10, "D")]
)
def test_iso_zones_group2_rigid(v, expected):
    assert iso20816.zone(v, iso20816.limits("group2", "rigid")) == expected


def test_iso_unknown_class():
    with pytest.raises(ValueError):
        iso20816.limits("group9", "rigid")


def codes(**kw):
    bf = bearing_frequencies(BearingGeometry(9, 7.94, 39.04), 24.75)
    f = extract_features(waveform(seed=3, **kw), FS, 24.75, bf)
    return diagnose(f, iso20816.limits("group2", "rigid"))


def test_healthy_has_no_findings():
    zone, findings = codes()
    assert zone == "A" and findings == []


def test_unbalance():
    zone, findings = codes(one_x=4.0)
    assert {"UNBALANCE", "ISO_ZONE_C"} <= {f.code for f in findings}


def test_misalignment():
    _, findings = codes(one_x=2.0, two_x=2.2)
    assert "MISALIGNMENT" in {f.code for f in findings}


def test_zone_d_is_critical():
    zone, findings = codes(one_x=6.0)
    assert zone == "D"
    assert any(f.code == "ISO_ZONE_D" and f.severity == "critical" for f in findings)


def test_bearing_outer_race():
    bf = bearing_frequencies(BearingGeometry(9, 7.94, 39.04), 24.75)
    _, findings = codes(bpfo_hz=bf.bpfo, bearing_amp_g=1.2)
    assert any(f.code == "BEARING_OUTER_RACE" for f in findings)


def test_baseline_and_anomaly():
    rows = [
        {
            "velocity_rms_mm_s": 1.0 + i * 0.01,
            "accel_rms_g": 0.05,
            "kurtosis": 3.0,
            "crest_factor": 3.5,
        }
        for i in range(10)
    ]
    b = build_baseline(rows)
    normal = {"velocity_rms_mm_s": 1.05, "accel_rms_g": 0.05, "kurtosis": 3.0, "crest_factor": 3.5}
    worse = dict(normal, velocity_rms_mm_s=2.0)
    assert anomaly_score(normal, b) < 1
    assert anomaly_score(worse, b) > 3
    # improvements are not anomalies (one-sided)
    assert anomaly_score(dict(normal, velocity_rms_mm_s=0.5), b) == 0


def test_baseline_needs_two_rows():
    with pytest.raises(ValueError):
        build_baseline(
            [{"velocity_rms_mm_s": 1, "accel_rms_g": 1, "kurtosis": 1, "crest_factor": 1}]
        )


def test_health_index_ordering():
    assert health_index("A", None, 3) == 100
    assert health_index("A", 10, 3) < health_index("A", 0.5, 3)
    assert health_index("D", 0, 3) < health_index("C", 0, 3) < health_index("B", 0, 3)


def test_trend_projection():
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    pts = [(t0 + timedelta(days=d), 1.0 + 0.1 * d) for d in range(10)]
    r = linear_trend(pts, limit=4.5)
    assert r.slope_per_day == pytest.approx(0.1)
    assert r.days_to_limit == pytest.approx(26.0, abs=0.01)  # from 1.9 to 4.5


def test_trend_flat_or_short():
    t0 = datetime(2026, 1, 1, tzinfo=UTC)
    assert linear_trend([(t0, 1.0), (t0 + timedelta(days=1), 1.0)], 4.5) is None
    flat = linear_trend([(t0 + timedelta(days=d), 1.0) for d in range(5)], 4.5)
    assert flat.days_to_limit is None


@pytest.mark.parametrize("shaft_hz", [2.5, 5.0, 9.9, 10.1, 25.0])
def test_running_speed_vibration_counts_at_any_speed(shaft_hz):
    # Below 600 r/min the 1x component lies outside the usual band of 10-1000 Hz.
    x = waveform(fs=2048, seconds=16, shaft_hz=shaft_hz, one_x=3.0, two_x=0, three_x=0, seed=1)
    assert extract_features(x, 2048, shaft_hz).velocity_rms_mm_s == pytest.approx(3.0, rel=0.08)


def test_custom_limits_replace_those_of_the_class():
    assert iso20816.limits("group2", "rigid", [1, 2, 3]) == (1, 2, 3)
