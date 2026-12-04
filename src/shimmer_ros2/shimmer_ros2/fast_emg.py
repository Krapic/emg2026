"""Causal AC RMS of raw EMG, shared by ROS and recording replay."""

from collections import deque

import numpy as np

from shimmer_ros2.grip_data import MAX_EMG_GAP_NS

WINDOW_MS = 50.0
HOP_MS = 25.0


class CausalEmgRms:
    """Emit the de-meaned RMS of the latest contiguous window."""

    def __init__(self, sampling_hz, window_ms=WINDOW_MS, hop_ms=HOP_MS):
        if not all(np.isfinite(value) and value > 0
                   for value in (sampling_hz, window_ms, hop_ms)):
            raise ValueError('Frekvencija, prozor i korak brzog EMG-a moraju biti pozitivni.')
        self.window = deque(maxlen=max(2, round(sampling_hz * window_ms / 1000)))
        self.hop_ns = max(1, round(hop_ms * 1_000_000))
        self.reset()

    def reset(self):
        self.window.clear()
        self.last_stamp = None
        self.next_output = None

    def push(self, stamp_ns, value_mv):
        if self.last_stamp is not None and not 0 < stamp_ns - self.last_stamp <= MAX_EMG_GAP_NS:
            self.reset()
        if not np.isfinite(value_mv):
            self.reset()
            return None
        self.last_stamp = stamp_ns
        self.window.append(value_mv)
        if len(self.window) < self.window.maxlen:
            return None
        if self.next_output is not None and stamp_ns < self.next_output:
            return None
        # Advance relative to the actual emitted sample, never filling gaps.
        self.next_output = stamp_ns + self.hop_ns
        return float(np.std(self.window))
