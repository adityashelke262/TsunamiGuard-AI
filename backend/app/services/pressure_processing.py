
from statistics import median
from typing import Optional

from sqlalchemy import and_, or_
from sqlalchemy.orm import Session

from app.models.sensor_reading import SensorReading
from app.services.signal_filtering import rolling_median_filter


def calculate_pressure_baseline(
    historical_pressures: list[float]
) -> Optional[float]:
    """
    Estimate background pressure using the median
    of historical measurements.
    """

    valid_pressures = [
        float(value)
        for value in historical_pressures
        if value is not None and value > 0
    ]

    if not valid_pressures:
        return None

    return median(valid_pressures)


def get_pressure_baseline_from_db(
    db: Session,
    device_id: str,
    current_reading_id: Optional[int] = None,
    current_measured_at=None,
    window_size: int = 30,
    min_samples: int = 5
) -> Optional[float]:
    """
    Retrieve recent historical GOOD pressure readings
    and calculate their unfiltered median baseline.

    The current reading is excluded.
    """

    if window_size < min_samples or min_samples < 1:
        raise ValueError(
            "window_size must be >= min_samples >= 1"
        )

    query = (
        db.query(SensorReading.pressure_hpa)
        .filter(
            SensorReading.device_id == device_id,
            SensorReading.quality_status == "GOOD",
            SensorReading.pressure_hpa.isnot(None),
            SensorReading.pressure_hpa > 0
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

    pressures = [
        row[0]
        for row in historical_rows
    ]

    if len(pressures) < min_samples:
        return None

    return calculate_pressure_baseline(pressures)


def get_filtered_pressure_baseline_from_db(
    db: Session,
    device_id: str,
    current_reading_id: Optional[int] = None,
    current_measured_at=None,
    window_size: int = 30,
    min_samples: int = 5,
    filter_window: int = 3
) -> Optional[float]:
    """
    Retrieve historical GOOD pressure readings,
    apply rolling median filtering, and calculate
    the filtered pressure baseline.

    Historical readings are arranged chronologically
    before filtering.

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
        db.query(SensorReading.pressure_hpa)
        .filter(
            SensorReading.device_id == device_id,
            SensorReading.quality_status == "GOOD",
            SensorReading.pressure_hpa.isnot(None),
            SensorReading.pressure_hpa > 0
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

    # Reverse so filtering happens chronologically.
    pressures = [
        row[0]
        for row in reversed(historical_rows)
    ]

    if len(pressures) < min_samples:
        return None

    filtered_pressures = rolling_median_filter(
        values=pressures,
        window_size=filter_window
    )

    return calculate_pressure_baseline(
        filtered_pressures
    )


def calculate_pressure_anomaly(
    current_pressure_hpa: Optional[float],
    baseline_pressure_hpa: Optional[float]
) -> Optional[float]:
    """
    Calculate deviation from background pressure.
    Unit: hPa.
    """

    if current_pressure_hpa is None:
        return None

    if baseline_pressure_hpa is None:
        return None

    return current_pressure_hpa - baseline_pressure_hpa


def calculate_pressure_variation_rate(
    previous_pressure_hpa: Optional[float],
    current_pressure_hpa: Optional[float],
    elapsed_seconds: Optional[float]
) -> Optional[float]:
    """
    Calculate pressure change per second.
    Unit: hPa/second.
    """

    if previous_pressure_hpa is None:
        return None

    if current_pressure_hpa is None:
        return None

    if elapsed_seconds is None or elapsed_seconds <= 0:
        return None

    return (
        current_pressure_hpa - previous_pressure_hpa
    ) / elapsed_seconds
