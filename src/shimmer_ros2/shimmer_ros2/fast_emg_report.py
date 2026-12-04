"""Replay a causal EMG RMS forecast using recorded receipt times."""

import csv
import json
from pathlib import Path

import numpy as np

from shimmer_ros2.fast_emg import CausalEmgRms
from shimmer_ros2.grip_data import ID_PATTERN, fit_model, interpolate, metrics, predict

MAX_FORCE_GAP_NS = 50_000_000


def _replay(root, recording_id, window_ms, hop_ms):
    if not ID_PATTERN.fullmatch(recording_id):
        raise ValueError(f'Neispravan identifikator snimke: {recording_id}')
    folder = Path(root) / 'recordings' / recording_id
    metadata = json.loads((folder / 'metadata.json').read_text(encoding='utf-8'))
    if len(metadata['emg_topics']) != 1:
        raise ValueError('Ovaj pokus koristi snimku s jednim Shimmerom.')
    topic, = metadata['emg_topics']
    raw_topic = topic.replace('/emg_processed', '/emg_stream')
    sampling_hz = metadata['streams'][raw_topic]['expected_hz']
    rms = CausalEmgRms(sampling_hz, window_ms, hop_ms)

    frames = metadata['frame_ids'][topic]
    with (folder / 'raw_emg1.csv').open(encoding='utf-8', newline='') as stream:
        rows = [(int(row['stamp_ns']), int(row['received_ns']), float(row['ch1_mv']))
                for row in csv.DictReader(stream) if row['frame_id'] in frames]
    # A sample can take part in the replay only after it has arrived.
    outputs = []
    for stamp, received, value in sorted(rows, key=lambda row: row[1]):
        level = rms.push(stamp, value)
        if level is not None:
            outputs.append((stamp, received, level))
    if len(outputs) < 3:
        raise ValueError('Nema dovoljno poruka za kauzalni EMG.')
    stamps = np.array([stamp for stamp, _, _ in outputs], dtype=np.int64)
    receipts = np.array([received for _, received, _ in outputs], dtype=np.int64)
    levels = np.array([level for _, _, level in outputs])
    gaps = np.diff(stamps)
    valid = (gaps > 0) & (gaps <= 2 * rms.hop_ns)
    keep = valid[1:] & valid[:-1]
    features = np.column_stack((levels[2:], levels[2:] - levels[1:-1],
                                levels[2:] - levels[:-2]))

    with (folder / 'force.csv').open(encoding='utf-8', newline='') as stream:
        force = {int(row['stamp_ns']): float(row['force_n']) for row in csv.DictReader(stream)}
    force_stamps = np.array(sorted(force), dtype=np.int64)
    if len(force_stamps) < 2:
        raise ValueError('Snimka nema dovoljno uzoraka sile.')
    measured = np.array([force[stamp] for stamp in force_stamps])
    return (topic, frames, sampling_hz), (receipts[2:][keep], features[keep],
                                         force_stamps, measured)


def _target(data, horizon_ms):
    received, features, force_stamps, force = data
    actual, covered = interpolate(received + horizon_ms * 1_000_000, force_stamps,
                                  force[:, None], MAX_FORCE_GAP_NS)
    return features, actual[:, 0], covered


def compare_fast_emg(root, training_id, validation_id, horizons_ms, window_ms, hop_ms):
    """Compare direct forecasts with holding an estimate made at raw receipt."""
    if training_id == validation_id:
        raise ValueError('Za provjeru odaberite drugu snimku.')
    training_schema, training = _replay(root, training_id, window_ms, hop_ms)
    validation_schema, validation = _replay(root, validation_id, window_ms, hop_ms)
    if training_schema != validation_schema:
        raise ValueError('Snimke moraju koristiti isti uređaj i EMG frekvenciju.')
    x, y, covered = _target(training, 0)
    hold = fit_model(x[covered], y[covered], 1.0)
    bounds = (0.0, float(training[3].max()))
    rows = []
    for horizon in horizons_ms:
        x, y, covered = _target(training, horizon)
        model = fit_model(x[covered], y[covered], 1.0)
        x, y, covered = _target(validation, horizon)
        rows.append({
            'horizon_ms': horizon,
            'samples': int(covered.sum()),
            'hold_rmse_n': metrics(y[covered], predict(x[covered], *hold, bounds))['rmse_n']
            if covered.any() else None,
            'direct_rmse_n': metrics(y[covered], predict(x[covered], *model, bounds))['rmse_n']
            if covered.any() else None,
        })
    return rows
