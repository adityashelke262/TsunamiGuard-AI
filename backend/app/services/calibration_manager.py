
from datetime import datetime, timezone
from math import isfinite

from sqlalchemy.orm import Session

from app.models.sensor_calibration import SensorCalibration


SUPPORTED_CALIBRATIONS = {
    "pressure_ms5837": {
        "required": {"scale", "offset"}
    },
    "water_level": {
        "required": {"scale", "offset"}
    },
    "accelerometer_adxl355": {
        "required": {
            "scale_x", "offset_x",
            "scale_y", "offset_y",
            "scale_z", "offset_z"
        }
    }
}


def validate_calibration_data(
    sensor_type: str,
    calibration_data: dict
):
    if sensor_type not in SUPPORTED_CALIBRATIONS:
        raise ValueError(
            f"Unsupported sensor type: {sensor_type}"
        )

    required_fields = SUPPORTED_CALIBRATIONS[
        sensor_type
    ]["required"]

    missing_fields = required_fields - set(calibration_data)

    if missing_fields:
        raise ValueError(
            f"Missing calibration parameters: {sorted(missing_fields)}"
        )

    for key in required_fields:
        value = calibration_data[key]

        if isinstance(value, bool):
            raise ValueError(f"{key} must be numeric")

        try:
            numeric_value = float(value)
        except (TypeError, ValueError):
            raise ValueError(f"{key} must be numeric")

        if not isfinite(numeric_value):
            raise ValueError(f"{key} must be finite")


def create_calibration(
    db: Session,
    device_id: str,
    sensor_type: str,
    calibration_data: dict,
    measurement_unit: str,
    calibration_method: str,
    reference_value: float = None,
    notes: str = None
):
    """
    Create a new calibration version.

    The previous active calibration is deactivated.
    Historical records are preserved.

    The caller is responsible for committing or
    rolling back the database transaction.
    """

    validate_calibration_data(
        sensor_type,
        calibration_data
    )

    existing_records = (
        db.query(SensorCalibration)
        .filter(
            SensorCalibration.device_id == device_id,
            SensorCalibration.sensor_type == sensor_type
        )
        .with_for_update()
        .all()
    )

    latest_version = max(
        (
            record.calibration_version
            for record in existing_records
        ),
        default=0
    )

    for record in existing_records:
        if record.is_active:
            record.is_active = False

    new_calibration = SensorCalibration(
        device_id=device_id,
        sensor_type=sensor_type,
        calibration_version=latest_version + 1,
        calibration_data=calibration_data,
        reference_value=reference_value,
        measurement_unit=measurement_unit,
        calibration_method=calibration_method,
        is_active=True,
        notes=notes,
        calibrated_at=datetime.now(timezone.utc)
    )

    db.add(new_calibration)
    db.flush()

    return new_calibration
