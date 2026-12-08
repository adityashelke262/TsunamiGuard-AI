
from typing import Optional

from scipy.signal import butter, sosfiltfilt


def low_pass_filter(
    values: list[float],
    sampling_hz: float,
    cutoff_hz: float,
    order: int = 4
) -> list[float]:
    """
    Apply a Butterworth low-pass filter.

    This suppresses frequencies above the selected
    cutoff frequency.

    Sampling frequency and cutoff must be selected
    according to the actual sensor configuration
    and intended signal-analysis band.
    """

    if sampling_hz <= 0:
        raise ValueError(
            "Sampling frequency must be positive"
        )

    if cutoff_hz <= 0 or cutoff_hz >= sampling_hz / 2:
        raise ValueError(
            "Cutoff must be below the Nyquist frequency"
        )

    if order < 1:
        raise ValueError(
            "Filter order must be positive"
        )

    if len(values) < 2 * (order + 1):
        raise ValueError(
            "Not enough samples for zero-phase filtering"
        )

    sos = butter(
        order,
        cutoff_hz,
        btype="lowpass",
        fs=sampling_hz,
        output="sos"
    )

    filtered = sosfiltfilt(
        sos,
        values
    )

    return filtered.tolist()


def filter_acceleration_axes(
    samples: list[dict],
    sampling_hz: float,
    cutoff_hz: float,
    order: int = 4
) -> list[dict]:
    """
    Filter X, Y and Z acceleration independently.
    """

    if not samples:
        return []

    x_values = [sample["x"] for sample in samples]
    y_values = [sample["y"] for sample in samples]
    z_values = [sample["z"] for sample in samples]

    filtered_x = low_pass_filter(
        x_values, sampling_hz, cutoff_hz, order
    )

    filtered_y = low_pass_filter(
        y_values, sampling_hz, cutoff_hz, order
    )

    filtered_z = low_pass_filter(
        z_values, sampling_hz, cutoff_hz, order
    )

    return [
        {
            "x": filtered_x[index],
            "y": filtered_y[index],
            "z": filtered_z[index]
        }
        for index in range(len(samples))
    ]
