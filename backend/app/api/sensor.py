
from datetime import datetime, timezone, timedelta

import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.sensor_reading import SensorReading
from app.models.processed_feature import ProcessedFeature
from app.models.ai_prediction import AIPrediction

from app.schemas.sensor import (
    SensorReadingCreate,
    SensorReadingResponse
)

from app.services.feature_engineering import process_sensor_reading
from app.services.data_quality import evaluate_sensor_quality

from app.services.pressure_processing import (
    get_pressure_baseline_from_db
)
from app.services.calibration import calibrate_sensor_packet
from app.services.model_inference import infer_and_store
from app.services.alerting import create_alert_from_prediction


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/api/v1/sensors",
    tags=["Sensor Data"]
)


@router.get("/dashboard/overview")
def get_dashboard_overview(db: Session = Depends(get_db)):
    """Return the latest non-sensitive monitoring values for the web dashboard."""
    latest_reading = (
        db.query(SensorReading)
        .order_by(SensorReading.measured_at.desc(), SensorReading.id.desc())
        .first()
    )

    if latest_reading is None:
        return {
            "monitoring_status": "AWAITING_DATA",
            "latest_reading": None,
            "latest_prediction": None,
            "message": "No sensor readings have been received yet.",
        }

    feature = (
        db.query(ProcessedFeature)
        .filter(ProcessedFeature.sensor_reading_id == latest_reading.id)
        .order_by(ProcessedFeature.id.desc())
        .first()
    )
    prediction = (
        db.query(AIPrediction)
        .filter(AIPrediction.sensor_reading_id == latest_reading.id)
        .order_by(AIPrediction.id.desc())
        .first()
    )

    return {
        "monitoring_status": (
            "OPERATIONAL" if latest_reading.quality_status == "GOOD" else "DEGRADED"
        ),
        "latest_reading": {
            "device_id": latest_reading.device_id,
            "measured_at": latest_reading.measured_at,
            "quality_status": latest_reading.quality_status,
            "pressure_hpa": latest_reading.pressure_hpa,
            "water_level_cm": latest_reading.water_level_cm,
            "transmission_delay_seconds": latest_reading.transmission_delay_seconds,
            "acceleration_rms": feature.acceleration_rms if feature else None,
        },
        "latest_prediction": (
            {
                "predicted_class": prediction.predicted_class,
                "probabilities": prediction.probabilities,
                "model_version": prediction.model_version,
                "created_at": prediction.created_at,
            }
            if prediction
            else None
        ),
        "message": "Latest received sensor packet.",
    }


@router.post(
    "/readings",
    response_model=SensorReadingResponse
)
def receive_sensor_data(
    data: SensorReadingCreate,
    db: Session = Depends(get_db)
):

    # ------------------------------------------
    # 1. GET SERVER RECEPTION TIME
    # ------------------------------------------

    received_at = datetime.now(timezone.utc)

    # ------------------------------------------
    # 2. VALIDATE DEVICE TIMESTAMP
    # ------------------------------------------

    if data.measured_at > received_at + timedelta(seconds=30):

        raise HTTPException(
            status_code=422,
            detail="Measurement timestamp is too far in the future"
        )

    try:

        # ------------------------------------------
        # 3. EVALUATE SENSOR DATA QUALITY
        # ------------------------------------------

        quality = evaluate_sensor_quality(
            data=data,
            received_at=received_at
        )

        # ------------------------------------------
        # 4. APPLY ACTIVE CALIBRATIONS
        # Raw values remain preserved below in raw_payload. Persisted readings
        # and all downstream features use calibrated values consistently.
        # ------------------------------------------

        raw_acceleration_samples = (
            [sample.model_dump() for sample in data.acceleration_samples]
            if data.acceleration_samples
            else ([data.acceleration.model_dump()] if data.acceleration else None)
        )
        calibrated_packet = calibrate_sensor_packet(
            db=db,
            device_id=data.device_id,
            pressure_hpa=data.pressure_hpa,
            water_level_cm=data.water_level_cm,
            acceleration_samples=raw_acceleration_samples,
        )
        calibrated_samples = calibrated_packet["acceleration_samples"]
        latest_acceleration = calibrated_samples[-1] if calibrated_samples else None

        # ------------------------------------------
        # 5. PRESERVE COMPLETE SENSOR PACKET
        # ------------------------------------------

        raw_data = data.model_dump(mode="json")

        # ------------------------------------------
        # 6. CREATE SENSOR READING
        # ------------------------------------------

        reading = SensorReading(

            device_id=data.device_id,

            # MS5837
            pressure_hpa=calibrated_packet["pressure_hpa"],
            water_temperature_c=data.water_temperature_c,

            # ADXL355
            acceleration_x=(
                latest_acceleration["x"]
                if latest_acceleration else None
            ),

            acceleration_y=(
                latest_acceleration["y"]
                if latest_acceleration else None
            ),

            acceleration_z=(
                latest_acceleration["z"]
                if latest_acceleration else None
            ),

            acceleration_sampling_hz=data.acceleration_sampling_hz,

            # Water-level sensor
            water_level_cm=calibrated_packet["water_level_cm"],

            # GPS
            latitude=data.gps.latitude if data.gps else None,
            longitude=data.gps.longitude if data.gps else None,
            gps_accuracy=data.gps.accuracy if data.gps else None,

            # Original packet
            raw_payload=raw_data,

            # Timestamps
            measured_at=data.measured_at,
            received_at=received_at,

            # Data quality
            quality_status=quality["quality_status"],
            quality_flags=quality["quality_flags"],
            transmission_delay_seconds=quality[
                "transmission_delay_seconds"
            ]
        )

        # ------------------------------------------
        # 7. ADD RAW READING
        # ------------------------------------------

        db.add(reading)
        db.flush()

        # ------------------------------------------
        # 8. GENERATE PROCESSED FEATURES
        # ------------------------------------------

        if reading.quality_status == "GOOD":

            # Calculate historical pressure baseline
            pressure_baseline = get_pressure_baseline_from_db(
                db=db,
                device_id=reading.device_id,
                current_reading_id=reading.id,
                current_measured_at=reading.measured_at,
                window_size=30,
                min_samples=5
            )

            # Generate processed features
            feature = process_sensor_reading(
                db=db,
                reading=reading,
                acceleration_samples=calibrated_samples,
                pressure_baseline_hpa=pressure_baseline
            )

            prediction, prediction_result = infer_and_store(
                sensor_reading_id=reading.id,
                feature=feature,
            )
            if prediction is not None:
                db.add(prediction)
                db.flush()
                alert = create_alert_from_prediction(prediction, prediction_result)
                if alert is not None:
                    db.add(alert)
        else:
            prediction = None
            prediction_result = {"status": "SKIPPED_QUALITY_GATE"}

        # ------------------------------------------
        # 9. COMMIT TRANSACTION
        # ------------------------------------------

        db.commit()
        db.refresh(reading)

        # ------------------------------------------
        # 10. RETURN RESPONSE
        # ------------------------------------------

        return SensorReadingResponse(
            success=True,
            message=(
                f"Sensor data stored successfully. "
                f"Data quality: {reading.quality_status}"
            ),
            reading_id=reading.id,
            device_id=reading.device_id,
            prediction_id=prediction.id if prediction else None,
            prediction_status=prediction_result["status"],
        )

    except HTTPException:
        db.rollback()
        raise

    except Exception:

        db.rollback()
        logger.exception("Sensor processing failed")

        raise HTTPException(
            status_code=500,
            detail="Sensor processing failed."
        )
