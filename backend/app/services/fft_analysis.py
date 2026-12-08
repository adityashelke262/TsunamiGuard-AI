
import numpy as np
from typing import Optional


def perform_fft_analysis(
    signal: list[float],
    sampling_hz: float
) -> dict:
    """
    Perform one-sided FFT analysis of a real-valued signal.

    Returns frequency bins, amplitude spectrum,
    dominant frequency and frequency resolution.
    """

    if sampling_hz <= 0:
        raise ValueError(
            "Sampling frequency must be positive"
        )

    if len(signal) < 4:
        raise ValueError(
            "At least four samples are required"
        )

    values = np.asarray(signal, dtype=float)

    if not np.all(np.isfinite(values)):
        raise ValueError(
            "Signal contains non-finite values"
        )

    # Remove DC component.
    values = values - np.mean(values)

    # Apply Hann window to reduce spectral leakage.
    window = np.hanning(len(values))

    windowed_signal = values * window

    # Calculate real FFT.
    fft_values = np.fft.rfft(windowed_signal)

    frequencies = np.fft.rfftfreq(
        len(values),
        d=1.0 / sampling_hz
    )

    # Calculate amplitude spectrum.
    amplitude = (
        2.0 * np.abs(fft_values) / np.sum(window)
    )

    amplitude[0] /= 2.0

    if len(values) % 2 == 0:
        amplitude[-1] /= 2.0

    # Ignore DC component when finding dominant frequency.
    dominant_index = np.argmax(amplitude[1:]) + 1

    return {
        "frequencies": frequencies.tolist(),
        "amplitudes": amplitude.tolist(),
        "dominant_frequency_hz": float(
            frequencies[dominant_index]
        ),
        "frequency_resolution_hz": (
            sampling_hz / len(values)
        ),
        "sample_count": len(values)
    }
