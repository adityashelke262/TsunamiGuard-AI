
from statistics import median
from typing import Optional

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.models.sensor_reading import SensorReading
from app.services.signal_filtering import rolling_median_filter


# --------------------------------------------------
# 1. CONVERT ULTRASONIC DISTANCE INTO WATER LEVEL
# --------------------------------------------------

def calculate_water_level(
    sensor_height_cm: float,
    measured_distance_cm: float
) -> float:
    """
    Convert ultrasonic distance into water level.

    sensor_height_cm:
        Distance from sensor reference point to tank bottom.

    measured_distance_cm:
        Distance from sensor to water surface.
    """

    if sensor_height_cm <= 0:
        raise ValueError(
            "Sensor height must be greater than zero"
        )

    if measured_distance_cm < 0:
        raise ValueError(
            "Measured distance cannot be negative"
        )

    water_level = sensor_height_cm - measured_distance_cm

    if water_level < 0:
        raise ValueError(
            "Measured distance exceeds sensor mounting height"
        )

    return water_level


# --------------------------------------------------
# 2. CALCULATE HISTORICAL WATER-LEVEL BASELINE
# --------------------------------------------------

def calculate_water_level_baseline(
    historical_levels: list[float]
) -> Optional[float]:
    """
    Calculate background water level using median.
    """

    valid_levels = [
        float(value)
        for value in historical_levels
        if value is not None and value >= 0
    ]

    if not valid_levels:
        return None

    return median(valid_levels)


# --------------------------------------------------
# 3. CALCULATE WATER-LEVEL ANOMALY
# --------------------------------------------------

def calculate_water_level_anomaly(
    current_level_cm: Optional[float],
    baseline_level_cm: Optional[float]
) -> Optional[float]:
    """
    Calculate deviation from background water level.

    Positive: water level is above baseline.
    Negative: water level is below baseline.

    Unit: cm.
    """

    if current_level_cm is None:
        return None

    if baseline_level_cm is None:
        return None

    return current_level_cm - baseline_level_cm


# --------------------------------------------------
# 4. CALCULATE WATER-LEVEL RATE
# --------------------------------------------------

def calculate_water_level_rate(
    previous_level_cm: Optional[float],
    current_level_cm: Optional[float],
    elapsed_seconds: Optional[float]
) -> Optional[float]:
    """
    Calculate water-level change per second.

    Unit: cm/second.
    """

    if previous_level_cm is None:
        return None

    if current_level_cm is None:
        return None

    if elapsed_seconds is None or elapsed_seconds <= 0:
        return None

    return (
        current_level_cm - previous_level_cm
    ) / elapsed_seconds


# --------------------------------------------------
# 5. FILTER WATER-LEVEL SIGNAL
# --------------------------------------------------

def filter_water_level_signal(
    water_levels: list[Optional[float]],
    window_size: int = 3
) -> list[Optional[float]]:
    """
    Reduce isolated fluctuations using rolling median.
    """

    return rolling_median_filter(
        values=water_levels,
        window_size=window_size
    )


# --------------------------------------------------
# 6. GET WATER-LEVEL BASELINE FROM DATABASE
# --------------------------------------------------

def get_water_level_baseline_from_db(
    db: Session,
    device_id: str,
    current_reading_id: Optional[int] = None,
    current_measured_at=None,
    window_size: int = 30,
    min_samples: int = 5,
    filter_window: int = 3
) -> Optional[float]:
    """
    Retrieve historical GOOD water-level readings,
    filter them and calculate their median baseline.

    Readings are arranged chronologically before
    applying the rolling median filter.

    The current reading is excluded.
    """

    if window_size < min_samples or min_samples < 1:
        raise ValueError(
            "window_size must be >= min_samples >= 1"
        )

    if filter_window < 1 or filter_window % 2 == 0:
        raise ValueError(
            "filter_window must be a positive odd number"
        )

    query = (
        db.query(SensorReading.water_level_cm)
        .filter(
            SensorReading.device_id == device_id,
            SensorReading.quality_status == "GOOD",
            SensorReading.water_level_cm.isnot(None),
            SensorReading.water_level_cm >= 0
        )
    )

    if current_reading_id is not None and current_measured_at is not None:
        query = query.filter(
            or_(
                SensorReading.measured_at < current_measured_at,
                and_(
                    SensorReading.measured_at == current_measured_at,
                    SensorReading.id < current_reading_id,
                ),
            )
        )
    elif current_reading_id is not None:
        query = query.filter(SensorReading.id != current_reading_id)

    historical_rows = (
        query
        .order_by(
            SensorReading.measured_at.desc(),
            SensorReading.id.desc()
        )
        .limit(window_size)
        .all()
    )

    # Arrange readings chronologically.
    water_levels = [
        row[0]
        for row in reversed(historical_rows)
    ]

    if len(water_levels) < min_samples:
        return None

    # Apply rolling median filtering.
    filtered_levels = filter_water_level_signal(
        water_levels,
        window_size=filter_window
    )

    # Calculate background baseline.
    return calculate_water_level_baseline(
        filtered_levels
    )
