
from app.services.accelerometer_processing import (
    calculate_acceleration_features
)

from app.services.accelerometer_filtering import (
    filter_acceleration_axes
)

from app.services.fft_analysis import (
    perform_fft_analysis
)


def process_accelerometer_signal(
    samples: list[dict],
    sampling_hz: float,
    cutoff_hz: float = 5.0
) -> dict:
    """
    Unified accelerometer signal-processing pipeline.

    Steps:
    1. Validate sample count and sampling frequency.
    2. Filter X, Y and Z axes independently.
    3. Calculate statistical features from filtered data.
    4. Perform FFT analysis on each filtered axis.

    This is an initial offline processing pipeline.
    """

    if len(samples) < 10:
        raise ValueError(
            "At least 10 samples are required"
        )

    if sampling_hz <= 0:
        raise ValueError(
            "Sampling frequency must be positive"
        )

    filtered_samples = filter_acceleration_axes(
        samples=samples,
        sampling_hz=sampling_hz,
        cutoff_hz=cutoff_hz,
        order=4
    )

    features = calculate_acceleration_features(
        filtered_samples
    )

    x_signal = [
        sample["x"] for sample in filtered_samples
    ]

    y_signal = [
        sample["y"] for sample in filtered_samples
    ]

    z_signal = [
        sample["z"] for sample in filtered_samples
    ]

    x_fft = perform_fft_analysis(
        x_signal,
        sampling_hz
    )

    y_fft = perform_fft_analysis(
        y_signal,
        sampling_hz
    )

    z_fft = perform_fft_analysis(
        z_signal,
        sampling_hz
    )

    return {
        "sampling_hz": sampling_hz,
        "cutoff_hz": cutoff_hz,
        "sample_count": len(samples),
        "filtered_samples": filtered_samples,
        "features": features,
        "frequency_analysis": {
            "x": x_fft,
            "y": y_fft,
            "z": z_fft
        }
    }
