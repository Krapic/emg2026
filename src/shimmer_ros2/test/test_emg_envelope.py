"""Check the sliding EMG envelope against the block processing it replaces."""

import numpy as np
import pytest

from shimmer_ros2.emg_envelope import EmgEnvelope, spectral_gain

HZ = 512.0
SIZE = 256
WINDOW = 156
MASK = [(1.9, 2.1, 0.05), (9.9, 10.1, 0.5), (49.9, 50.1, 0.375), (123.9, 202.1, 5.25)]


def settings():
    _, gain = spectral_gain(SIZE, HZ, 0.1, 203.0, [(0.0, 0.0)], MASK)
    weights = (1 - 2.5e-4) ** np.arange(WINDOW)
    return gain, weights / weights.sum()


def grip_like(seconds=12, seed=1):
    """Offset and drift as in a real recording, with bursts of activity."""
    t = np.arange(round(seconds * HZ)) / HZ
    level = 0.02 + 0.5 * (np.sin(2 * np.pi * 0.2 * t) > 0.3)
    return -34 + 0.4 * t + np.random.default_rng(seed).normal(size=len(t)) * level


def run(envelope, signal, first=0):
    stamps, values, arrived = [], [], []
    for index, value in enumerate(signal, first):
        for stamp, sample in envelope.push(index, value) or []:
            stamps.append(stamp)
            values.append(sample)
            arrived.append(index)
    return np.array(stamps), np.array(values), np.array(arrived)


def test_gain_follows_cutoffs_and_mask():
    freqs, gain = spectral_gain(SIZE, HZ, 0.1, 203.0, [(59.9, 60.1)], MASK)
    assert freqs[1] == 2.0 and len(gain) == SIZE // 2 + 1
    assert gain[0] == 0 and gain[freqs >= 203.0].max() == 0 and gain[freqs == 60.0] == 0
    assert gain[freqs == 2.0] == 0.05 and gain[freqs == 50.0] == 0.375
    assert gain[freqs == 20.0] == 1.0 and gain[freqs == 150.0] == 5.25


def test_whole_block_hop_is_the_original_block_processing():
    gain, weights = settings()
    signal = grip_like(4)
    stamps, values, arrived = run(EmgEnvelope(gain, weights, SIZE), signal)

    blocks = len(signal) // SIZE
    filtered = np.concatenate([
        np.fft.irfft(np.fft.rfft(signal[i * SIZE:(i + 1) * SIZE]) * gain, SIZE)
        for i in range(blocks)])
    expected = np.convolve(np.abs(filtered), weights[::-1], mode='valid')
    assert list(stamps) == list(range(WINDOW - 1, blocks * SIZE))
    assert np.allclose(values, expected, rtol=1e-9, atol=1e-12)
    # A sample is published only when its block is complete.
    assert set(arrived % SIZE) == {SIZE - 1}
    assert (arrived - stamps).max() == SIZE - 1


def test_sliding_block_publishes_each_sample_once_and_soon():
    gain, weights = settings()
    hop, guard = 13, 10
    stamps, values, arrived = run(EmgEnvelope(gain, weights, hop, guard), grip_like())
    assert arrived[0] == SIZE - 1
    assert np.all(np.diff(stamps) == 1)
    delay = arrived - stamps
    assert delay.min() == guard and delay.max() == guard + hop - 1
    assert np.isfinite(values).all() and values.min() >= 0


def test_sliding_block_keeps_the_envelope_of_block_processing():
    gain, weights = settings()
    signal = grip_like()
    block_stamps, block, _ = run(EmgEnvelope(gain, weights, SIZE), signal)
    stamps, sliding, _ = run(EmgEnvelope(gain, weights, 13, 10), signal)
    _, shared_block, shared = np.intersect1d(block_stamps, stamps, return_indices=True)
    block, sliding = block[shared_block], sliding[shared]
    assert np.corrcoef(block, sliding)[0, 1] > 0.995
    assert np.median(np.abs(block - sliding)) < 0.03 * block.mean()
    # Activity stays far above rest, as the estimator needs.
    assert np.percentile(sliding, 90) > 4 * np.percentile(sliding, 10)


def test_unsmoothed_output_is_the_rectified_filtered_block():
    gain, weights = settings()
    envelope = EmgEnvelope(gain, weights, 13, 10, smooth=False)
    stamps, values, _ = run(envelope, grip_like(1))
    assert np.all(np.diff(stamps) == 1) and stamps[-1] == len(grip_like(1)) - 1 - 10 - (
        (len(grip_like(1)) - SIZE) % 13)
    start = SIZE - 10 - 13
    assert np.allclose(values[-13:], np.abs(envelope.filtered[start:start + 13]))
    signed = EmgEnvelope(gain, weights, 13, 10, rectify=False, smooth=False)
    _, raw_values, _ = run(signed, grip_like(1))
    assert raw_values.min() < 0 < raw_values.max()


def test_reset_needs_a_full_block_again():
    gain, weights = settings()
    envelope = EmgEnvelope(gain, weights, 13, 10)
    signal = grip_like(3)
    run(envelope, signal)
    envelope.reset()
    assert envelope.spectrum is None
    stamps, values, arrived = run(envelope, signal, first=10_000)
    assert arrived[0] == 10_000 + SIZE - 1 and stamps[0] > 10_000
    fresh_stamps, fresh, _ = run(EmgEnvelope(gain, weights, 13, 10), signal, first=10_000)
    assert np.array_equal(stamps, fresh_stamps) and np.array_equal(values, fresh)


@pytest.mark.parametrize('hop, guard', [(0, 0), (SIZE + 1, 0), (13, -1), (200, 100)])
def test_rejects_hop_and_guard_outside_the_block(hop, guard):
    gain, weights = settings()
    with pytest.raises(ValueError):
        EmgEnvelope(gain, weights, hop, guard)
