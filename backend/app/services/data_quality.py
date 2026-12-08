
from datetime import datetime, timezone


# --------------------------------------------------
# DATA QUALITY CONFIGURATION
# --------------------------------------------------

MAX_FUTURE_SECONDS = 30
MAX_DELAY_SECONDS = 300

# The fourth-order zero-phase filter requires more than its 15-sample padding
# length. Keeping this in the quality gate prevents otherwise-valid API input
# from failing later during feature engineering.
MIN_ACCELERATION_SAMPLES = 16
MIN_ACCELERATION_SAMPLING_HZ = 10.0


# --------------------------------------------------
# UNIFIED SENSOR DATA QUALITY CHECK
# --------------------------------------------------

def evaluate_sensor_quality(data, received_at=None):

    if received_at is None:
        received_at = datetime.now(timezone.utc)

    flags = []

    measured_at = data.measured_at

    # ----------------------------------------------
    # 1. TIMESTAMP VALIDATION
    # ----------------------------------------------

    if measured_at.tzinfo is None:

        flags.append("INVALID_TIMESTAMP")
        transmission_delay = None

    else:

        measured_at = measured_at.astimezone(timezone.utc)

        transmission_delay = (
            received_at - measured_at
        ).total_seconds()

        if transmission_delay < -MAX_FUTURE_SECONDS:
            flags.append("FUTURE_TIMESTAMP")

        elif transmission_delay > MAX_DELAY_SECONDS:
            flags.append("DELAYED_TRANSMISSION")

    # ----------------------------------------------
    # 2. MS5837 PRESSURE
    # ----------------------------------------------

    if data.pressure_hpa is None:
        flags.append("PRESSURE_UNAVAILABLE")

    elif data.pressure_hpa <= 0:
        flags.append("INVALID_PRESSURE")

    # ----------------------------------------------
    # 3. MS5837 TEMPERATURE
    # ----------------------------------------------

    if data.water_temperature_c is None:
        flags.append("TEMPERATURE_UNAVAILABLE")

    # ----------------------------------------------
    # 4. ADXL355 ACCELERATION
    # ----------------------------------------------

    samples = data.acceleration_samples

    if samples:

        if len(samples) < MIN_ACCELERATION_SAMPLES:
            flags.append("INSUFFICIENT_ACCELERATION_SAMPLES")

        if data.acceleration_sampling_hz is None:
            flags.append("SAMPLING_FREQUENCY_UNAVAILABLE")

        elif data.acceleration_sampling_hz <= MIN_ACCELERATION_SAMPLING_HZ:
            flags.append("INVALID_ACCELERATION_SAMPLING_FREQUENCY")

    elif data.acceleration is None:

        flags.append("ACCELERATION_UNAVAILABLE")

    else:
        # A single three-axis value is retained in the raw packet but cannot
        # supply the windowed statistical/FFT features required downstream.
        flags.append("INSUFFICIENT_ACCELERATION_SAMPLES")

    if (
        not samples
        and data.acceleration_sampling_hz is not None
    ):
        flags.append("SAMPLING_BATCH_UNAVAILABLE")

    # ----------------------------------------------
    # 5. WATER LEVEL
    # ----------------------------------------------

    if data.water_level_cm is None:
        flags.append("WATER_LEVEL_UNAVAILABLE")

    elif data.water_level_cm < 0:
        flags.append("INVALID_WATER_LEVEL")

    # ----------------------------------------------
    # 6. GPS
    # ----------------------------------------------

    if data.gps is None:
        flags.append("GPS_UNAVAILABLE")

    # ----------------------------------------------
    # 7. OVERALL QUALITY STATUS
    # ----------------------------------------------

    critical_flags = {
        "INVALID_TIMESTAMP",
        "FUTURE_TIMESTAMP",
        "PRESSURE_UNAVAILABLE",
        "INVALID_PRESSURE",
        "ACCELERATION_UNAVAILABLE",
        "INVALID_WATER_LEVEL",
        "WATER_LEVEL_UNAVAILABLE",
        "INSUFFICIENT_ACCELERATION_SAMPLES",
        "SAMPLING_FREQUENCY_UNAVAILABLE",
        "INVALID_ACCELERATION_SAMPLING_FREQUENCY",
        "DELAYED_TRANSMISSION"
    }

    has_critical_issue = any(
        flag in critical_flags
        for flag in flags
    )

    quality_status = (
        "DEGRADED"
        if has_critical_issue
        else "GOOD"
    )

    return {
        "quality_status": quality_status,
        "quality_flags": flags,
        "transmission_delay_seconds": transmission_delay
    }
