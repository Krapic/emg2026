#!/usr/bin/env python

import collections

import numpy as np
import rclpy  # type: ignore
from emg_grip_interfaces.msg import Emg, Fft  # type: ignore
from rclpy.executors import ExternalShutdownException  # type: ignore
from rclpy.node import Node  # type: ignore
from rclpy.publisher import Publisher  # type: ignore
from rclpy.qos import QoSProfile  # type: ignore

from shimmer_ros2.emg_envelope import GUARD_MS, HOP_MS, EmgEnvelope, spectral_gain
from shimmer_ros2.fast_emg import HOP_MS as FAST_HOP_MS, WINDOW_MS, CausalEmgRms
from shimmer_ros2.grip_data import NS


class EMGProcessor(Node):
    def __init__(self) -> None:
        """Read raw EMG from emg_stream and publish three derived streams:
        1) emg_fft topic with FFT and iFFT data, once per FFT block length
        2) emg_processed topic with processed EMG (rectified and smoothed)
        3) emg_fast_rms topic with causal RMS of channel 1
        """
        super().__init__('emg_processor')
        self.param_defaults: dict[str, float | int | bool | list] = {
            'sampling_rate': 992.96969699,  # Hz
            'window_size_fft_relative': 0.5,  # fraction of sampling rate
            'window_size_ema_relative': 0.304138,  # fraction of sampling rate
            'band_stop': [
                0.0,
                0.01,
            ],  # list of low, high ranges [low, high, low, high ...]
            'hpf_cutoff': 0.1,  # Hz, high pass filter cutoff frequency
            'lpf_cutoff': 203.0,  # Hz, low pass filter cutoff frequency
            'fft_mask': [
                0.0,
                0.01,
                0.0,
            ],  # list of low, high, multiplier [low, high, multiplier,...]
            'rectify': True,  # rectify signal after iFFT
            'smooth': True,  # smooth signal after rectification
            'ema_decay': 2.5e-4,  # EMA decay factor for smoothing
            'queue_size': 10,  # queue size for FFT and smoothing
            # The FFT block advances by this much; 0 keeps separate blocks,
            # each published whole once it is full.
            'processed_hop_ms': HOP_MS,
            # Newest part of a sliding block left to the next block.
            'processed_guard_ms': GUARD_MS,
            'fast_rms_window_ms': WINDOW_MS,
            'fast_rms_hop_ms': FAST_HOP_MS,
        }
        # TODO: get sampling__rate from shimmer publisher topic
        # Declare all parameters into a single dict
        self.params: dict[str, float | int | bool | list] = {
            key: self.declare_parameter(key, default_value).value
            for key, default_value in self.param_defaults.items()
        }
        # Compute window sizes, round FFT window to nearest even number
        self.window_size_fft: int = round(
            self.params['window_size_fft_relative'] * self.params['sampling_rate']  # type: ignore
        )
        self.window_size_fft += self.window_size_fft % 2  # type: ignore
        self.window_size_ema: int = round(
            self.params['window_size_ema_relative'] * self.params['sampling_rate']  # type: ignore
        )
        self.ema_decay: float = self.params['ema_decay']  # type: ignore
        # Create EMA window using decay factor
        self.window_ema = np.array(
            [(1 - self.ema_decay) ** i for i in range(self.window_size_ema)],
            dtype=np.float32,
        )
        self.window_ema /= np.sum(self.window_ema)

        # Convert band_stop to [[low, high], ...] and fft_mask to
        # [[low, high, multiplier], ...]
        self.band_stop: list[list[float]] = [
            self.params['band_stop'][i : i + 2]  # type: ignore
            for i in range(0, len(self.params['band_stop'] or []), 2)  # type: ignore
        ]
        self.fft_mask: list[list[float]] = [
            self.params['fft_mask'][i : i + 3]  # type: ignore
            for i in range(0, len(self.params['fft_mask'] or []), 3)  # type: ignore
        ]
        # Assign filter parameters to variables
        self.sampling_rate: float = self.params['sampling_rate']  # type: ignore
        self.fast_rms = CausalEmgRms(self.sampling_rate, self.params['fast_rms_window_ms'],
                                     self.params['fast_rms_hop_ms'])
        self.hpf_cutoff: float = self.params['hpf_cutoff']  # type: ignore
        self.lpf_cutoff: float = self.params['lpf_cutoff']  # type: ignore
        self.ema_decay: float = self.params['ema_decay']  # type: ignore
        hop_ms: float = self.params['processed_hop_ms']  # type: ignore
        guard_ms: float = self.params['processed_guard_ms']  # type: ignore
        if not (np.isfinite(hop_ms) and np.isfinite(guard_ms) and hop_ms >= 0 and guard_ms >= 0):
            raise ValueError('processed_hop_ms i processed_guard_ms ne smiju biti negativni.')
        if hop_ms:
            self.hop: int = min(self.window_size_fft,
                                max(1, round(hop_ms * self.sampling_rate / 1000)))
        else:
            self.hop = self.window_size_fft
        sliding = self.hop < self.window_size_fft
        self.guard: int = round(guard_ms * self.sampling_rate / 1000) if sliding else 0
        self.freqs, gain = spectral_gain(
            self.window_size_fft, self.sampling_rate, self.hpf_cutoff, self.lpf_cutoff,
            self.band_stop, self.fft_mask)
        self.envelope = EmgEnvelope(gain, self.window_ema, self.hop, self.guard,
                                    self.params['rectify'], self.params['smooth'])
        self.get_logger().info(f'Sampling rate: {self.sampling_rate}')
        self.get_logger().info(f'FFT window size: {self.window_size_fft}')
        if sliding:
            self.get_logger().info(
                f'FFT block slides by {self.hop} samples, guard {self.guard} samples: '
                f'a sample is published {1000 * self.guard / self.sampling_rate:.0f} to '
                f'{1000 * (self.guard + self.hop) / self.sampling_rate:.0f} ms after it arrives')
        else:
            self.get_logger().info('FFT blocks do not overlap: a sample waits up to one block')
        self.get_logger().info(f'EMA window size: {self.window_size_ema}')
        if self.band_stop:
            self.get_logger().info(f'Band-stop frequencies: {self.band_stop}')
        self.get_logger().info(f'High pass cutoff frequency: {self.hpf_cutoff}')
        self.get_logger().info(f'Low pass cutoff frequency: {self.lpf_cutoff}')
        if self.fft_mask:
            self.get_logger().info(f'FFT custom mask length: {len(self.fft_mask)}')
        self.get_logger().info(f'Rectify signal: {self.params["rectify"]}')
        self.get_logger().info(f'Smooth signal: {self.params["smooth"]}')
        self.get_logger().info(f'EMA decay factor: {self.ema_decay}')
        self.get_logger().info(f'Queue size: {self.params["queue_size"]}')

        # Stamps of the newest block, for the FFT message
        self.timestamp: collections.deque = collections.deque(maxlen=self.window_size_fft)
        self.frame_id: str = ''
        self.last_stamp_ns = None
        self.since_fft: int = 0
        self.fft_msg: Fft = Fft()
        self.processed_emg_msg: Emg = Emg()

        # Create publishers
        self.publisher_fft: Publisher = self.create_publisher(
            msg_type=Fft,
            topic='emg_fft',
            qos_profile=QoSProfile(depth=self.params['queue_size']),
        )
        self.publisher_processed: Publisher = self.create_publisher(
            msg_type=Emg,
            topic='emg_processed',
            qos_profile=QoSProfile(depth=self.params['queue_size']),
        )
        self.publisher_fast_rms: Publisher = self.create_publisher(
            msg_type=Emg, topic='emg_fast_rms', qos_profile=QoSProfile(depth=10),
        )

        # Create subscriber to raw EMG topic
        self.subscription = self.create_subscription(
            msg_type=Emg,
            topic='emg_stream',
            callback=self.process_raw_emg_msgs,
            qos_profile=QoSProfile(depth=self.params['queue_size']),
        )
        self.get_logger().info('Processing EMG data. Press Ctrl+C to stop ...')

    def process_raw_emg_msgs(self, emg_msg) -> None:
        """Process raw EMG messages.

        Args:
            emg_data (Emg): The raw EMG data message.
        """
        stamp = emg_msg.header.stamp
        stamp_ns = stamp.sec * NS + stamp.nanosec
        if self.frame_id != emg_msg.header.frame_id:
            self.fast_rms.reset()
        rms = self.fast_rms.push(stamp_ns, emg_msg.emg_ch1)
        if rms is not None:
            fast = Emg()
            fast.header = emg_msg.header
            fast.emg_ch1 = rms
            self.publisher_fast_rms.publish(fast)
        if self.last_stamp_ns is not None and (
            self.frame_id != emg_msg.header.frame_id
            or not 0 < stamp_ns - self.last_stamp_ns <= 20_000_000
        ):
            # A disconnected sensor must warm up again before emitting features.
            self.envelope.reset()
            self.timestamp.clear()
            self.since_fft = 0
        self.frame_id = emg_msg.header.frame_id
        self.last_stamp_ns = stamp_ns
        self.timestamp.append(stamp)
        self.since_fft += 1
        processed = self.envelope.push(stamp, emg_msg.emg_ch1)
        if processed is None or not rclpy.ok():
            return
        if self.since_fft >= self.window_size_fft:
            # A sliding block still reports its spectrum once per block length.
            self.since_fft = 0
            self.publish_fft()
        self.processed_emg_msg.header.frame_id = self.frame_id
        for sample_stamp, sample in processed:
            self.processed_emg_msg.header.stamp = sample_stamp
            self.processed_emg_msg.emg_ch1 = sample
            self.publisher_processed.publish(self.processed_emg_msg)

    def publish_fft(self) -> None:
        """Publish the filtered spectrum and the filtered block it gives."""
        self.fft_msg.header.frame_id = self.frame_id
        # Frequencies and original timestamp
        self.fft_msg.fft_freqs = self.freqs.tolist()
        self.fft_msg.orig_timestamp = list(self.timestamp)
        # Keep last timestamp only for header
        self.fft_msg.header.stamp = self.timestamp[-1]
        # Channel 1
        self.fft_msg.amp_emg_ch1 = np.abs(self.envelope.spectrum).tolist()
        self.fft_msg.ifft_emg_ch1 = self.envelope.filtered.tolist()
        self.publisher_fft.publish(self.fft_msg)


def main(args=None) -> None:
    rclpy.init(args=args)
    node: EMGProcessor = EMGProcessor()
    try:
        # node.initialize_shimmer_start_streaming_emg()
        # Set to run destroy_node on shutdown
        rclpy.spin(node)
    except (KeyboardInterrupt, ExternalShutdownException):
        node.destroy_node()
    finally:
        if rclpy.ok():
            rclpy.shutdown()


if __name__ == '__main__':
    main()
