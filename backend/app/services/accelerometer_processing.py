
from math import sqrt
from statistics import mean, pstdev
from typing import Optional


def calculate_acceleration_magnitude(
    x: float,
    y: float,
    z: float
) -> float:
    """
    Calculate the magnitude of three-axis acceleration.

    Formula:
    magnitude = sqrt(x² + y² + z²)

    Input and output units are the same.
    """

    return sqrt(x**2 + y**2 + z**2)


def calculate_acceleration_features(
    samples: list[dict[str, float]]
) -> dict:
    """
    Calculate statistical acceleration features
    from a collection of three-axis samples.

    The mean of each axis is removed before calculating
    dynamic acceleration magnitude.

    This is an initial statistical processing method,
    not a validated seismic signal-processing method.
    """

    if len(samples) < 2:
        raise ValueError(
            "At least two acceleration samples are required"
        )

    x_values = [float(sample["x"]) for sample in samples]
    y_values = [float(sample["y"]) for sample in samples]
    z_values = [float(sample["z"]) for sample in samples]

    # Calculate mean acceleration for each axis.
    mean_x = mean(x_values)
    mean_y = mean(y_values)
    mean_z = mean(z_values)

    # Remove the mean component from each axis.
    dynamic_magnitudes = []

    for index in range(len(samples)):

        x_dynamic = x_values[index] - mean_x
        y_dynamic = y_values[index] - mean_y
        z_dynamic = z_values[index] - mean_z

        magnitude = calculate_acceleration_magnitude(
            x_dynamic,
            y_dynamic,
            z_dynamic
        )

        dynamic_magnitudes.append(magnitude)

    acceleration_rms = sqrt(
        mean([
            value**2
            for value in dynamic_magnitudes
        ])
    )

    acceleration_peak = max(dynamic_magnitudes)

    acceleration_std = pstdev(dynamic_magnitudes)

    return {
        "mean_x": mean_x,
        "mean_y": mean_y,
        "mean_z": mean_z,
        "acceleration_rms": acceleration_rms,
        "acceleration_peak": acceleration_peak,
        "acceleration_std": acceleration_std,
        "sample_count": len(samples)
    }


def calculate_acceleration_change(
    previous_rms: Optional[float],
    current_rms: Optional[float]
) -> Optional[float]:
    """
    Calculate change in RMS acceleration
    between two measurement windows.
    """

    if previous_rms is None or current_rms is None:
        return None

    return current_rms - previous_rms
