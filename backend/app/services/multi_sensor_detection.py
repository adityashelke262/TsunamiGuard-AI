
from datetime import datetime, timezone
from typing import Optional

from app.models.sensor_reading import SensorReading
from app.models.processed_feature import ProcessedFeature


# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

MIN_ACCELERATION_SAMPLES = 16


# --------------------------------------------------
# 1. TIMESTAMP NORMALIZATION
# --------------------------------------------------

def normalize_timestamp(timestamp: Optional[datetime]):
    """
    Convert a datetime into UTC.

    Reject timestamps without timezone information
    rather than assuming their timezone.
    """

    if timestamp is None:
        return None

    if timestamp.tzinfo is None:
        return None

    return timestamp.astimezone(timezone.utc)


# --------------------------------------------------
# 2. CHECK SENSOR READING AVAILABILITY
# --------------------------------------------------

def check_sensor_availability(
    sensor_reading: SensorReading
):
    """
    Check which physical sensor measurements
    are available in the reading.
    """

    return {
        "pressure": (
            sensor_reading.pressure_hpa is not None
        ),

        "water_level": (
            sensor_reading.water_level_cm is not None
        ),

        "acceleration": (
            sensor_reading.acceleration_x is not None
            and sensor_reading.acceleration_y is not None
            and sensor_reading.acceleration_z is not None
        ),

        "gps": (
            sensor_reading.latitude is not None
            and sensor_reading.longitude is not None
        )
    }


# --------------------------------------------------
# 3. CHECK ACCELEROMETER FEATURE AVAILABILITY
# --------------------------------------------------

def check_accelerometer_features(
    processed_feature: Optional[ProcessedFeature]
):
    """
    Check whether the processed accelerometer
    features are available.
    """

    if processed_feature is None:
        return {
            "available": False,
            "reason": "Processed features are unavailable."
        }

    sample_count = processed_feature.acceleration_sample_count

    required_features = [
        processed_feature.acceleration_rms,
        processed_feature.acceleration_peak,
        processed_feature.acceleration_std
    ]

    if sample_count is None or sample_count < MIN_ACCELERATION_SAMPLES:
        return {
            "available": False,
            "reason": "Insufficient accelerometer samples."
        }

    if any(value is None for value in required_features):
        return {
            "available": False,
            "reason": "Required accelerometer features are missing."
        }

    return {
        "available": True,
        "reason": "Accelerometer features are available.",
        "sample_count": sample_count,
        "rms": processed_feature.acceleration_rms,
        "peak": processed_feature.acceleration_peak,
        "std": processed_feature.acceleration_std,
        "dominant_frequency_x_hz": (
            processed_feature.dominant_frequency_x_hz
        ),
        "dominant_frequency_y_hz": (
            processed_feature.dominant_frequency_y_hz
        ),
        "dominant_frequency_z_hz": (
            processed_feature.dominant_frequency_z_hz
        )
    }


# --------------------------------------------------
# 4. CHECK SENSOR TIMESTAMP COMPATIBILITY
# --------------------------------------------------

def check_feature_ownership(
    sensor_reading: SensorReading,
    processed_feature: ProcessedFeature,
):
    """Confirm that the feature was generated from this exact reading.

    ``ProcessedFeature.created_at`` is a server processing time, not a sensor
    measurement time. Comparing it with ``measured_at`` incorrectly rejects
    buffered—but otherwise acceptable—packets. Freshness is enforced once by
    the ingestion quality gate using the configured transmission-delay policy.
    """
    compatible = processed_feature.sensor_reading_id == sensor_reading.id
    return {
        "compatible": compatible,
        "reason": (
            "Processed features belong to this sensor reading."
            if compatible
            else "Processed features do not belong to this sensor reading."
        ),
    }


# --------------------------------------------------
# 5. COMBINED SENSOR READINESS
# --------------------------------------------------

def evaluate_multi_sensor_readiness(
    sensor_reading: SensorReading,
    processed_feature: Optional[ProcessedFeature],
):
    """
    Evaluate whether the current reading is suitable
    for combined sensor analysis.
    """

    if sensor_reading is None:
        return {
            "ready": False,
            "reason": "Sensor reading is missing."
        }

    if sensor_reading.quality_status != "GOOD":
        return {
            "ready": False,
            "reason": "Sensor reading quality is not GOOD."
        }

    if processed_feature is None:
        return {
            "ready": False,
            "reason": "Processed features are missing."
        }

    if processed_feature.sensor_reading_id != sensor_reading.id:
        return {
            "ready": False,
            "reason": "Processed features do not belong to this reading."
        }

    availability = check_sensor_availability(sensor_reading)

    acceleration = check_accelerometer_features(
        processed_feature
    )

    ownership_check = check_feature_ownership(
        sensor_reading=sensor_reading,
        processed_feature=processed_feature,
    )

    return {
        "ready": ownership_check["compatible"],
        "device_id": sensor_reading.device_id,
        "reading_id": sensor_reading.id,
        "sensor_availability": availability,
        "accelerometer_features": acceleration,
        "feature_ownership": ownership_check,
        "reason": (
            "Reading is eligible for multi-sensor analysis."
            if ownership_check["compatible"]
            else ownership_check["reason"]
        )
    }
