"""Forecast grip force a fraction of a second ahead from its own recent history.

Hankel dynamic mode decomposition: the last second of the force estimate is
stacked into delayed copies, a linear map that advances them by one sample is
fitted, and its eigenvalues extrapolate the signal. Follows the prediction step
of Bazina et al., "Koopman-driven Grip Force Prediction Through EMG Sensing"
(arXiv:2409.17340), with optional refined Rayleigh-Ritz modes. Uses only NumPy.
"""

import numpy as np

from shimmer_ros2.grip_data import NS

# Chosen on the two bundled recordings that contain gripping; revisit them once
# recordings that follow the protocol exist.
FORECAST_HZ = 40.0
WINDOW_SEC = 1.0
DELAYS = 4
MODES = 4
# The history must not bridge an outage of the estimate.
MAX_GAP_NS = 50_000_000
HORIZONS_MS = (100, 250, 500)
PERIOD_NS = round(NS / FORECAST_HZ)
WINDOW_SAMPLES = round(WINDOW_SEC * FORECAST_HZ)


def dmd_modes(before, after, modes, refined):
    """Fit Ritz values and modes from consecutive columns of a Hankel matrix."""
    if refined:
        # Apply the same column scaling to each paired snapshot (Algorithm 3.1,
        # Drmač, Mezić and Mohr, arXiv:1708.02685). Zero columns carry no input.
        norms = np.linalg.norm(before, axis=0)
        weights = np.divide(1.0, norms, out=np.zeros_like(norms), where=norms > 0)
        before, after = before * weights, after * weights

    left, singular, right = np.linalg.svd(before, full_matrices=False)
    rank = min(modes, int(np.sum(singular > 1e-8 * singular[0])))
    if rank == 0:
        return np.empty(0, dtype=complex), left[:, :0]

    basis = left[:, :rank]
    advanced_basis = after @ right[:rank].T / singular[:rank]
    projected = basis.T @ advanced_basis
    if not refined:
        eigenvalues, vectors = np.linalg.eig(projected)
        return eigenvalues.astype(complex), basis @ vectors

    eigenvalues = np.linalg.eigvals(projected).astype(complex)
    vectors = np.empty((rank, rank), dtype=complex)
    for index, value in enumerate(eigenvalues):
        # The last right singular vector minimizes ||(A U - value U) w||
        # for unit w. Work directly in the small Hankel space (§3.3).
        _, _, right = np.linalg.svd(advanced_basis - value * basis, full_matrices=False)
        vectors[:, index] = right[-1].conj()
    return eigenvalues, basis @ vectors


def hankel_dmd(series, steps, delays=DELAYS, modes=MODES, *, refined=False):
    """Extrapolate a uniformly sampled series `steps` samples past its end.

    `steps` may hold fractions of a sample. The forecast continues from the
    last sample, so a zero step returns it unchanged.
    """
    series = np.asarray(series, dtype=float)
    steps = np.asarray(steps, dtype=float)
    scale = np.abs(series).max()
    count = len(series) - delays + 1
    if count < 2:
        raise ValueError('Povijest je kraća od broja odgoda.')
    if scale == 0:
        return np.zeros(len(steps))
    hankel = np.stack([series[row:row + count] for row in range(delays)]) / scale
    eigenvalues, shapes = dmd_modes(hankel[:, :-1], hankel[:, 1:], modes, refined)
    rank = len(eigenvalues)
    if rank == 0:
        return np.full(len(steps), series[-1])
    # A growing mode fits a rise inside the window but runs away beyond it.
    radius = np.abs(eigenvalues)
    eigenvalues /= np.maximum(radius, 1)
    # One amplitude per mode, fitted to every snapshot of the window.
    powers = eigenvalues[None, :] ** np.arange(count)[:, None]
    design = (powers[:, None, :] * shapes[None, :, :]).reshape(count * delays, rank)
    amplitudes, *_ = np.linalg.lstsq(design, hankel.T.reshape(-1).astype(complex), rcond=None)
    newest = shapes[-1] * amplitudes * powers[-1]
    change = ((eigenvalues[None, :] ** steps[:, None] - 1) * newest).sum(axis=1).real
    # Forecasting the change keeps the fit error at the last sample out of the result.
    return series[-1] + scale * change


def recent_history(stamps, values):
    """Resample the last window onto the forecast grid; None when it is not covered."""
    stamps = np.asarray(stamps, dtype=np.int64)
    values = np.asarray(values, dtype=float)
    if len(stamps) < 2:
        return None
    start = stamps[-1] - (WINDOW_SAMPLES - 1) * PERIOD_NS
    first = np.searchsorted(stamps, start, side='right') - 1
    if first < 0 or np.diff(stamps[first:]).max() > MAX_GAP_NS:
        return None
    seconds = (stamps[first:] - stamps[-1]) / NS
    grid = -np.arange(WINDOW_SAMPLES - 1, -1, -1) / FORECAST_HZ
    history = np.interp(grid, seconds, values[first:])
    return history if np.isfinite(history).all() else None


def forecast(stamps, values, horizons_ns, bounds=None, *, refined=False):
    """Forecast the series at each horizon past its last stamp; None without enough history.

    `bounds` is the (lowest, highest) force the result may take, usually the
    range seen in training.
    """
    history = recent_history(stamps, values)
    if history is None:
        return None
    result = hankel_dmd(history, np.asarray(horizons_ns, dtype=float) / PERIOD_NS,
                        refined=refined)
    return result if bounds is None else np.clip(result, *bounds)


def compare(times, signal, truth, horizons_ms=HORIZONS_MS, issue_ns=50_000_000,
            *, bounds=None, emg=None, refined=False):
    """Score forecasts of `signal` against `truth` and against holding the last value.

    A forecast is issued every `issue_ns` from the samples up to that moment.
    Optional EMG channels are compared with the forecast after centring each
    series and scaling it to unit standard deviation at the scored targets.
    """
    times = np.asarray(times, dtype=np.int64)
    horizons_ns = np.asarray(horizons_ms, dtype=np.int64) * 1_000_000
    errors = [([], []) for _ in horizons_ms]
    paired = [([], []) for _ in horizons_ms]
    if emg is not None:
        emg = np.asarray(emg, dtype=float)
    next_issue = times[0]
    for end in range(1, len(times)):
        if times[end] < next_issue:
            continue
        next_issue = times[end] + issue_ns
        first = np.searchsorted(times, times[end] - 2 * NS)
        values = forecast(times[first:end + 1], signal[first:end + 1], horizons_ns, bounds,
                          refined=refined)
        if values is None:
            continue
        targets = times[end] + horizons_ns
        after = np.searchsorted(times, targets)
        for index, (target, right) in enumerate(zip(targets, after)):
            # The truth must be measured around the target, not bridged over a gap.
            if right >= len(times) or times[right] - times[right - 1] > MAX_GAP_NS:
                continue
            weight = (target - times[right - 1]) / (times[right] - times[right - 1])
            actual = truth[right - 1] + weight * (truth[right] - truth[right - 1])
            errors[index][0].append(values[index] - actual)
            errors[index][1].append(signal[end] - actual)
            if emg is not None:
                paired[index][0].append(values[index])
                paired[index][1].append(emg[right - 1] + weight * (emg[right] - emg[right - 1]))
    rows = []
    for horizon, (forecast_error, hold_error), (predicted, observed_emg) in zip(
            horizons_ms, errors, paired):
        row = {'horizon_ms': int(horizon), 'forecasts': len(forecast_error)}
        if forecast_error:
            row['forecast_rmse_n'] = float(np.sqrt(np.mean(np.square(forecast_error))))
            row['hold_rmse_n'] = float(np.sqrt(np.mean(np.square(hold_error))))
            if emg is not None:
                predicted = np.asarray(predicted)
                spread = float(predicted.std())
                row['forecast_emg_shape_rmse'] = []
                for channel in np.asarray(observed_emg).T:
                    channel_spread = float(channel.std())
                    shape_rmse = None
                    if spread > 1e-12 and channel_spread > 1e-12:
                        difference = ((predicted - predicted.mean()) / spread
                                      - (channel - channel.mean()) / channel_spread)
                        shape_rmse = float(np.sqrt(np.mean(np.square(difference))))
                    row['forecast_emg_shape_rmse'].append(shape_rmse)
        rows.append(row)
    return rows
