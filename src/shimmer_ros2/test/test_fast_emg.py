import pytest

from shimmer_ros2.fast_emg import CausalEmgRms


def test_uses_only_trailing_samples_and_removes_offset():
    rms = CausalEmgRms(200, window_ms=10, hop_ms=5)
    assert rms.push(0, 98) is None
    assert rms.push(5_000_000, 102) == pytest.approx(2)
    assert rms.push(10_000_000, 102) == 0
    assert rms.push(15_000_000, 300) == pytest.approx(99)


def test_waits_for_a_new_window_after_a_gap_or_invalid_sample():
    rms = CausalEmgRms(200, window_ms=10, hop_ms=10)
    assert rms.push(0, 0) is None
    assert rms.push(5_000_000, 2) == pytest.approx(1)
    assert rms.push(10_000_000, 2) is None
    assert rms.push(40_000_000, 10) is None
    assert rms.push(45_000_000, 14) == pytest.approx(2)
    assert rms.push(50_000_000, float('nan')) is None
    assert rms.push(55_000_000, 2) is None
    assert rms.push(60_000_000, 4) == pytest.approx(1)
