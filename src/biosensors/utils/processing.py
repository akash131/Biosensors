"""Data processing utilities for biosensor data."""

from typing import Optional
import numpy as np
from numpy.typing import ArrayLike


def moving_average(data: ArrayLike, window_size: int = 5) -> np.ndarray:
    """
    Calculate moving average of data.

    Args:
        data: Input data array.
        window_size: Size of the moving window.

    Returns:
        Array of moving averages.
    """
    data = np.asarray(data)
    if len(data) < window_size:
        return data
    weights = np.ones(window_size) / window_size
    return np.convolve(data, weights, mode='valid')


def detect_anomalies(
    data: ArrayLike,
    threshold_std: float = 2.0,
    window_size: Optional[int] = None
) -> list[int]:
    """
    Detect anomalous values in biosensor data.

    Args:
        data: Input data array.
        threshold_std: Number of standard deviations for anomaly threshold.
        window_size: Window size for local statistics. If None, use global stats.

    Returns:
        List of indices where anomalies were detected.
    """
    data = np.asarray(data)
    anomalies = []

    if window_size is None:
        # Global statistics
        mean = np.mean(data)
        std = np.std(data)
        if std == 0:
            return []
        for i, value in enumerate(data):
            if abs(value - mean) > threshold_std * std:
                anomalies.append(i)
    else:
        # Local statistics with sliding window
        for i in range(len(data)):
            start = max(0, i - window_size // 2)
            end = min(len(data), i + window_size // 2 + 1)
            window = data[start:end]
            mean = np.mean(window)
            std = np.std(window)
            if std > 0 and abs(data[i] - mean) > threshold_std * std:
                anomalies.append(i)

    return anomalies


def calculate_trend(
    data: ArrayLike,
    timestamps: Optional[ArrayLike] = None
) -> dict:
    """
    Calculate trend information for biosensor data.

    Args:
        data: Input data array.
        timestamps: Optional array of timestamps (in seconds).

    Returns:
        Dictionary with trend information including slope, direction, and rate.
    """
    data = np.asarray(data)
    n = len(data)

    if n < 2:
        return {"slope": 0, "direction": "stable", "rate": 0, "r_squared": 0}

    if timestamps is not None:
        x = np.asarray(timestamps)
    else:
        x = np.arange(n)

    # Linear regression
    x_mean = np.mean(x)
    y_mean = np.mean(data)

    numerator = np.sum((x - x_mean) * (data - y_mean))
    denominator = np.sum((x - x_mean) ** 2)

    if denominator == 0:
        slope = 0
    else:
        slope = numerator / denominator

    # Calculate R-squared
    y_pred = slope * (x - x_mean) + y_mean
    ss_res = np.sum((data - y_pred) ** 2)
    ss_tot = np.sum((data - y_mean) ** 2)
    r_squared = 1 - (ss_res / ss_tot) if ss_tot != 0 else 0

    # Determine direction
    threshold = 0.001  # Minimum slope to consider non-stable
    if slope > threshold:
        direction = "rising"
        if slope > threshold * 10:
            direction = "rising_rapidly"
    elif slope < -threshold:
        direction = "falling"
        if slope < -threshold * 10:
            direction = "falling_rapidly"
    else:
        direction = "stable"

    return {
        "slope": float(slope),
        "direction": direction,
        "rate": float(abs(slope)),
        "r_squared": float(r_squared),
    }


def resample_data(
    data: ArrayLike,
    timestamps: ArrayLike,
    target_rate_hz: float,
    method: str = "linear"
) -> tuple[np.ndarray, np.ndarray]:
    """
    Resample biosensor data to a target sampling rate.

    Args:
        data: Input data array.
        timestamps: Array of timestamps in seconds.
        target_rate_hz: Target sampling rate in Hz.
        method: Interpolation method ('linear', 'nearest', 'cubic').

    Returns:
        Tuple of (resampled_data, new_timestamps).
    """
    from scipy import interpolate

    data = np.asarray(data)
    timestamps = np.asarray(timestamps)

    if len(data) < 2:
        return data, timestamps

    # Create new timestamp array
    duration = timestamps[-1] - timestamps[0]
    n_samples = int(duration * target_rate_hz) + 1
    new_timestamps = np.linspace(timestamps[0], timestamps[-1], n_samples)

    # Interpolate
    if method == "nearest":
        kind = "nearest"
    elif method == "cubic" and len(data) >= 4:
        kind = "cubic"
    else:
        kind = "linear"

    interp_func = interpolate.interp1d(
        timestamps, data, kind=kind, fill_value="extrapolate"
    )
    resampled_data = interp_func(new_timestamps)

    return resampled_data, new_timestamps


def calculate_hrv_metrics(rr_intervals: ArrayLike) -> dict:
    """
    Calculate heart rate variability metrics from R-R intervals.

    Args:
        rr_intervals: Array of R-R intervals in milliseconds.

    Returns:
        Dictionary with HRV metrics (SDNN, RMSSD, pNN50, etc.).
    """
    rr = np.asarray(rr_intervals)

    if len(rr) < 2:
        return {}

    # Time domain metrics
    sdnn = float(np.std(rr))  # Standard deviation of NN intervals
    mean_rr = float(np.mean(rr))
    mean_hr = 60000 / mean_rr if mean_rr > 0 else 0

    # Successive differences
    diff_rr = np.diff(rr)
    rmssd = float(np.sqrt(np.mean(diff_rr ** 2)))  # Root mean square of successive differences

    # pNN50 - percentage of successive differences > 50ms
    nn50 = np.sum(np.abs(diff_rr) > 50)
    pnn50 = float(nn50 / len(diff_rr) * 100) if len(diff_rr) > 0 else 0

    return {
        "sdnn": sdnn,
        "rmssd": rmssd,
        "pnn50": pnn50,
        "mean_rr": mean_rr,
        "mean_hr": mean_hr,
        "min_rr": float(np.min(rr)),
        "max_rr": float(np.max(rr)),
    }


def filter_signal(
    data: ArrayLike,
    sampling_rate: float,
    low_cutoff: Optional[float] = None,
    high_cutoff: Optional[float] = None,
    order: int = 4
) -> np.ndarray:
    """
    Apply a Butterworth filter to biosensor data.

    Args:
        data: Input data array.
        sampling_rate: Sampling rate in Hz.
        low_cutoff: Low cutoff frequency for highpass/bandpass.
        high_cutoff: High cutoff frequency for lowpass/bandpass.
        order: Filter order.

    Returns:
        Filtered data array.
    """
    from scipy import signal

    data = np.asarray(data)
    nyquist = sampling_rate / 2

    if low_cutoff is not None and high_cutoff is not None:
        # Bandpass filter
        low = low_cutoff / nyquist
        high = high_cutoff / nyquist
        b, a = signal.butter(order, [low, high], btype='band')
    elif low_cutoff is not None:
        # Highpass filter
        low = low_cutoff / nyquist
        b, a = signal.butter(order, low, btype='high')
    elif high_cutoff is not None:
        # Lowpass filter
        high = high_cutoff / nyquist
        b, a = signal.butter(order, high, btype='low')
    else:
        return data

    return signal.filtfilt(b, a, data)
