
from statistics import median
from typing import Optional


def rolling_median_filter(
    values: list[Optional[float]],
    window_size: int = 3
) -> list[Optional[float]]:
    """
    Apply a rolling median filter to a pressure signal.

    - Uses an odd-sized rolling window.
    - Preserves the original number of samples.
    - Ignores None values within each window.
    - Keeps None when a window contains no valid values.

    Raw sensor measurements are never modified.
    """

    if window_size < 1 or window_size % 2 == 0:
        raise ValueError(
            "window_size must be a positive odd number"
        )

    if not values:
        return []

    filtered_values = []
    half_window = window_size // 2

    for index in range(len(values)):

        start = max(0, index - half_window)
        end = min(
            len(values),
            index + half_window + 1
        )

        window = [
            float(value)
            for value in values[start:end]
            if value is not None
        ]

        if not window:
            filtered_values.append(None)
        else:
            filtered_values.append(median(window))

    return filtered_values
