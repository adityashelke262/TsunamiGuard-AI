
from typing import Optional

from app.models.sensor_reading import SensorReading
from app.models.processed_feature import ProcessedFeature

from app.services.pressure_processing import (
    calculate_pressure_anomaly
)

from app.services.water_level_processing import (
    calculate_water_level_anomaly
)

from app.services.multi_sensor_detection import (
    evaluate_multi_sensor_readiness
)


# --------------------------------------------------
# DETECTION STATUS
# --------------------------------------------------

INSUFFICIENT_DATA = "INSUFFICIENT_DATA"
UNCLASSIFIED = "UNCLASSIFIED"
NORMAL = "NORMAL"
ABNORMAL = "ABNORMAL"


# --------------------------------------------------
# DETECTION SEVERITY
# --------------------------------------------------

LOW = "LOW"
MEDIUM = "MEDIUM"
HIGH = "HIGH"


# --------------------------------------------------
# DETECTION RESULT
# --------------------------------------------------

def create_detection_result(
    status: str,
    severity: str,
    triggered_conditions: list,
    explanation: str,
    supporting_data: Optional[dict] = None
):
    return {
        "status": status,
        "severity": severity,
        "triggered_conditions": triggered_conditions,
        "explanation": explanation,
        "supporting_data": supporting_data or {}
    }


# --------------------------------------------------
# 1. INPUT VALIDATION
# --------------------------------------------------

def validate_detection_inputs(
    sensor_reading: SensorReading,
    processed_feature: ProcessedFeature
):
    if sensor_reading is None or processed_feature is None:
        return False

    if sensor_reading.quality_status != "GOOD":
        return False

    if processed_feature.sensor_reading_id != sensor_reading.id:
        return False

    return True


# --------------------------------------------------
# 2. PRESSURE ANALYSIS
# --------------------------------------------------

def analyze_pressure(
    sensor_reading: SensorReading,
    processed_feature: ProcessedFeature,
    baseline_pressure_hpa: Optional[float]
):
    current_pressure = sensor_reading.pressure_hpa

    if current_pressure is None or baseline_pressure_hpa is None:
        return {
            "available": False,
            "current_pressure_hpa": current_pressure,
            "baseline_pressure_hpa": baseline_pressure_hpa,
            "pressure_deviation_hpa": None,
            "pressure_rate_hpa_per_second": processed_feature.pressure_rate,
            "condition": INSUFFICIENT_DATA,
            "explanation": "Current pressure or historical pressure baseline is unavailable."
        }

    deviation = calculate_pressure_anomaly(
        current_pressure_hpa=current_pressure,
        baseline_pressure_hpa=baseline_pressure_hpa
    )

    return {
        "available": True,
        "current_pressure_hpa": current_pressure,
        "baseline_pressure_hpa": baseline_pressure_hpa,
        "pressure_deviation_hpa": deviation,
        "pressure_rate_hpa_per_second": processed_feature.pressure_rate,
        "condition": UNCLASSIFIED,
        "explanation": "Pressure deviation and variation rate calculated."
    }


# --------------------------------------------------
# 3. WATER-LEVEL ANALYSIS
# --------------------------------------------------

def analyze_water_level(
    sensor_reading: SensorReading,
    processed_feature: ProcessedFeature,
    baseline_water_level_cm: Optional[float]
):
    current_level = sensor_reading.water_level_cm

    if current_level is None or baseline_water_level_cm is None:
        return {
            "available": False,
            "current_water_level_cm": current_level,
            "baseline_water_level_cm": baseline_water_level_cm,
            "water_level_deviation_cm": None,
            "water_level_rate_cm_per_second": processed_feature.water_level_rate,
            "condition": INSUFFICIENT_DATA,
            "explanation": "Current water level or historical baseline is unavailable."
        }

    deviation = calculate_water_level_anomaly(
        current_level_cm=current_level,
        baseline_level_cm=baseline_water_level_cm
    )

    return {
        "available": True,
        "current_water_level_cm": current_level,
        "baseline_water_level_cm": baseline_water_level_cm,
        "water_level_deviation_cm": deviation,
        "water_level_rate_cm_per_second": processed_feature.water_level_rate,
        "condition": UNCLASSIFIED,
        "explanation": "Water-level deviation and rate calculated."
    }


# --------------------------------------------------
# 4. ACCELEROMETER ANALYSIS
# --------------------------------------------------

def analyze_accelerometer(
    processed_feature: ProcessedFeature
):
    sample_count = processed_feature.acceleration_sample_count

    rms = processed_feature.acceleration_rms
    peak = processed_feature.acceleration_peak
    std = processed_feature.acceleration_std

    frequency_x = processed_feature.dominant_frequency_x_hz
    frequency_y = processed_feature.dominant_frequency_y_hz
    frequency_z = processed_feature.dominant_frequency_z_hz

    available = (
        sample_count is not None
        and sample_count >= 10
        and rms is not None
        and peak is not None
        and std is not None
    )

    if not available:
        return {
            "available": False,
            "sample_count": sample_count,
            "acceleration_rms": rms,
            "acceleration_peak": peak,
            "acceleration_std": std,
            "dominant_frequency_x_hz": frequency_x,
            "dominant_frequency_y_hz": frequency_y,
            "dominant_frequency_z_hz": frequency_z,
            "condition": INSUFFICIENT_DATA,
            "explanation": "Accelerometer features are missing or insufficient."
        }

    return {
        "available": True,
        "sample_count": sample_count,
        "acceleration_rms": rms,
        "acceleration_peak": peak,
        "acceleration_std": std,
        "dominant_frequency_x_hz": frequency_x,
        "dominant_frequency_y_hz": frequency_y,
        "dominant_frequency_z_hz": frequency_z,
        "condition": UNCLASSIFIED,
        "explanation": "Accelerometer features are available."
    }


# --------------------------------------------------
# 5. COMBINED DETECTION ENGINE
# --------------------------------------------------

def run_detection(
    sensor_reading: SensorReading,
    processed_feature: ProcessedFeature,
    baseline_pressure_hpa: Optional[float] = None,
    baseline_water_level_cm: Optional[float] = None
):

    if not validate_detection_inputs(
        sensor_reading,
        processed_feature
    ):
        return create_detection_result(
            status=INSUFFICIENT_DATA,
            severity=LOW,
            triggered_conditions=[],
            explanation="Sensor data is missing, degraded, or mismatched."
        )

    # Check multi-sensor readiness.
    readiness = evaluate_multi_sensor_readiness(
        sensor_reading=sensor_reading,
        processed_feature=processed_feature
    )

    if not readiness["ready"]:
        return create_detection_result(
            status=INSUFFICIENT_DATA,
            severity=LOW,
            triggered_conditions=[],
            explanation=readiness["reason"],
            supporting_data={
                "multi_sensor_readiness": readiness
            }
        )

    # Run individual sensor analyses.
    pressure_result = analyze_pressure(
        sensor_reading,
        processed_feature,
        baseline_pressure_hpa
    )

    water_result = analyze_water_level(
        sensor_reading,
        processed_feature,
        baseline_water_level_cm
    )

    acceleration_result = analyze_accelerometer(
        processed_feature
    )

    available_components = [
        name
        for name, result in [
            ("pressure", pressure_result),
            ("water_level", water_result),
            ("acceleration", acceleration_result)
        ]
        if result["available"]
    ]

    if not available_components:
        status = INSUFFICIENT_DATA
        explanation = "No sensor analysis component has sufficient data."
    else:
        status = UNCLASSIFIED
        explanation = (
            "Multi-sensor readiness passed. Analysis completed for: "
            + ", ".join(available_components)
            + ". Validated abnormality classification rules are pending."
        )

    return create_detection_result(
        status=status,
        severity=LOW,
        triggered_conditions=[],
        explanation=explanation,
        supporting_data={
            "reading_id": sensor_reading.id,
            "device_id": sensor_reading.device_id,
            "multi_sensor_readiness": readiness,
            "pressure": pressure_result,
            "water_level": water_result,
            "acceleration": acceleration_result
        }
    )
