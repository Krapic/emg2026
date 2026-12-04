"""Spectral filtering, rectification and smoothing of raw EMG, shared by ROS and tests."""

from collections import deque

import numpy as np

HOP_MS = 25.0
GUARD_MS = 20.0


def spectral_gain(size, sampling_hz, hpf_cutoff, lpf_cutoff, band_stop=(), mask=()):
    """Return the rfft bin frequencies of a block and the multiplier of each bin."""
    freqs = np.fft.rfftfreq(size, 1.0 / sampling_hz)
    gain = np.ones(len(freqs))
    if hpf_cutoff:
        gain[freqs <= hpf_cutoff] = 0.0
    if lpf_cutoff:
        gain[freqs >= lpf_cutoff] = 0.0
    for low, high in band_stop:
        gain[(freqs >= low) & (freqs <= high)] = 0.0
    for low, high, multiplier in mask:
        gain[(freqs >= low) & (freqs <= high)] *= multiplier
    return freqs, gain


class EmgEnvelope:
    """Filter the newest block of raw EMG and emit the samples no earlier block covered.

    With hop equal to the block size this is the original processing: each
    block is filtered once and published whole, so a sample waits up to one
    block. With a shorter hop the block slides, and a sample waits guard plus
    at most hop.

    The filter treats a block as periodic, so the newest samples are distorted
    by the jump between the block's two ends. A sliding block takes exactly
    those samples. It therefore removes the line through the end points first
    and leaves the last guard samples to the next block.
    """

    def __init__(self, gain, weights, hop, guard=0, rectify=True, smooth=True):
        self.gain = np.asarray(gain, dtype=float)
        self.size = 2 * (len(self.gain) - 1)
        self.weights = np.asarray(weights, dtype=float)
        self.hop = int(hop)
        self.guard = int(guard)
        if (self.size < 2 or not 1 <= self.hop <= self.size or self.guard < 0
                or self.hop + self.guard > self.size or not len(self.weights)):
            raise ValueError('Korak i rub obrade EMG-a moraju stati u jedan blok.')
        self.sliding = self.hop < self.size
        self.rectify = rectify
        self.smooth = smooth
        self.ramp = np.linspace(0.0, 1.0, self.size)
        self.raw = deque(maxlen=self.size)
        self.stamps = deque(maxlen=self.hop + self.guard)
        self.reset()

    def reset(self):
        """Forget everything; the next output needs a full block again."""
        self.raw.clear()
        self.stamps.clear()
        self.pending = 0
        self.history = None
        self.spectrum = None
        self.filtered = None

    def push(self, stamp, value):
        """Add one raw sample.

        Return None until a block is due, then the finished (stamp, value)
        pairs. The spectrum and the filtered block stay available as attributes.
        """
        self.raw.append(value)
        self.stamps.append(stamp)
        self.pending += 1
        if len(self.raw) < self.size or self.pending < self.hop:
            return None
        self.pending = 0
        block = np.fromiter(self.raw, dtype=float, count=self.size)
        if self.sliding:
            block -= block[0] + (block[-1] - block[0]) * self.ramp
        self.spectrum = np.fft.rfft(block) * self.gain
        self.filtered = np.fft.irfft(self.spectrum, self.size)
        start = self.size - self.guard - self.hop
        samples = self.filtered[start:start + self.hop]
        if self.history is None:
            # The first block also supplies the samples the smoothing looks back on.
            samples = self.filtered[:start + self.hop]
        if self.rectify:
            samples = np.abs(samples)
        if self.smooth:
            if self.history is not None:
                samples = np.concatenate((self.history, samples))
            self.history = samples[max(0, len(samples) - len(self.weights) + 1):]
            if len(samples) < len(self.weights):
                return []
            samples = np.convolve(samples, self.weights[::-1], mode='valid')
        else:
            self.history = samples[:0]
        samples = samples[-self.hop:]
        stamps = list(self.stamps)[:self.hop][-len(samples):]
        return list(zip(stamps, samples.tolist()))
