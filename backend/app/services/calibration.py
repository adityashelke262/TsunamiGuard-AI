
from typing import Optional

from sqlalchemy.orm import Session

from app.models.sensor_calibration import SensorCalibration


def get_active_calibration(
    db: Session,
    device_id: str,
    sensor_type: str
) -> Optional[SensorCalibration]:

    return (
        db.query(SensorCalibration)
        .filter(
            SensorCalibration.device_id == device_id,
            SensorCalibration.sensor_type == sensor_type,
            SensorCalibration.is_active.is_(True)
        )
        .order_by(
            SensorCalibration.calibration_version.desc()
        )
        .first()
    )


def calibrate_scalar(
    raw_value: float,
    calibration_data: dict
) -> float:

    if "scale" not in calibration_data:
        raise ValueError("Calibration scale is missing")

    if "offset" not in calibration_data:
        raise ValueError("Calibration offset is missing")

    scale = float(calibration_data["scale"])
    offset = float(calibration_data["offset"])

    return (raw_value * scale) + offset


def apply_acceleration_calibration(
    raw_acceleration: dict,
    calibration_data: dict
) -> dict:

    calibrated = {}

    for axis in ("x", "y", "z"):

        scale_key = f"scale_{axis}"
        offset_key = f"offset_{axis}"

        if scale_key not in calibration_data:
            raise ValueError(
                f"Missing {scale_key} for accelerometer calibration"
            )

        if offset_key not in calibration_data:
            raise ValueError(
                f"Missing {offset_key} for accelerometer calibration"
            )

        raw_value = float(raw_acceleration[axis])
        scale = float(calibration_data[scale_key])
        offset = float(calibration_data[offset_key])

        calibrated[axis] = (raw_value - offset) * scale

    return calibrated


def calibrate_sensor_value(
    db: Session,
    device_id: str,
    sensor_type: str,
    raw_value: float
) -> dict:

    calibration = get_active_calibration(
        db,
        device_id,
        sensor_type
    )

    if calibration is None:
        return {
            "raw_value": raw_value,
            "calibrated_value": None,
            "is_calibrated": False,
            "calibration_version": None
        }

    if sensor_type not in (
        "pressure_ms5837",
        "water_level"
    ):
        raise ValueError(
            f"Scalar calibration is not supported for {sensor_type}"
        )

    calibrated_value = calibrate_scalar(
        raw_value,
        calibration.calibration_data
    )

    return {
        "raw_value": raw_value,
        "calibrated_value": calibrated_value,
        "is_calibrated": True,
        "calibration_version": calibration.calibration_version
    }


def calibrate_accelerometer(
    db: Session,
    device_id: str,
    raw_acceleration: dict
) -> dict:

    calibration = get_active_calibration(
        db,
        device_id,
        "accelerometer_adxl355"
    )

    if calibration is None:
        return {
            "raw_value": raw_acceleration,
            "calibrated_value": None,
            "is_calibrated": False,
            "calibration_version": None
        }

    calibrated_value = apply_acceleration_calibration(
        raw_acceleration,
        calibration.calibration_data
    )

    return {
        "raw_value": raw_acceleration,
        "calibrated_value": calibrated_value,
        "is_calibrated": True,
        "calibration_version": calibration.calibration_version
    }


def calibrate_sensor_packet(
    db: Session,
    device_id: str,
    pressure_hpa: Optional[float],
    water_level_cm: Optional[float],
    acceleration_samples: Optional[list[dict]],
) -> dict:
    """Apply active calibrations once per packet while retaining raw payloads.

    A sensor without an active calibration is passed through unchanged.  The
    caller stores the original packet separately for traceability.
    """
    pressure = pressure_hpa
    water_level = water_level_cm
    samples = acceleration_samples

    pressure_calibration = get_active_calibration(db, device_id, "pressure_ms5837")
    if pressure is not None and pressure_calibration is not None:
        pressure = calibrate_scalar(pressure, pressure_calibration.calibration_data)

    water_calibration = get_active_calibration(db, device_id, "water_level")
    if water_level is not None and water_calibration is not None:
        water_level = calibrate_scalar(water_level, water_calibration.calibration_data)

    acceleration_calibration = get_active_calibration(
        db, device_id, "accelerometer_adxl355"
    )
    if samples and acceleration_calibration is not None:
        samples = [
            apply_acceleration_calibration(sample, acceleration_calibration.calibration_data)
            for sample in samples
        ]

    return {
        "pressure_hpa": pressure,
        "water_level_cm": water_level,
        "acceleration_samples": samples,
        "calibration_versions": {
            "pressure_ms5837": (
                pressure_calibration.calibration_version if pressure_calibration else None
            ),
            "water_level": water_calibration.calibration_version if water_calibration else None,
            "accelerometer_adxl355": (
                acceleration_calibration.calibration_version
                if acceleration_calibration else None
            ),
        },
    }
