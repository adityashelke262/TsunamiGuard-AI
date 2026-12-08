
import logging

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy.exc import IntegrityError

from app.database.connection import get_db
from app.models.sensor_calibration import SensorCalibration

from app.schemas.calibration import (
    CalibrationCreate,
    CalibrationResponse
)

from app.services.calibration_manager import (
    create_calibration
)


logger = logging.getLogger(__name__)


router = APIRouter(
    prefix="/api/v1/calibrations",
    tags=["Sensor Calibration"]
)


@router.post(
    "/",
    response_model=CalibrationResponse,
    status_code=201
)
def register_calibration(
    data: CalibrationCreate,
    db: Session = Depends(get_db)
):
    try:
        calibration = create_calibration(
            db=db,
            device_id=data.device_id,
            sensor_type=data.sensor_type,
            calibration_data=data.calibration_data,
            measurement_unit=data.measurement_unit,
            calibration_method=data.calibration_method,
            reference_value=data.reference_value,
            notes=data.notes
        )

        db.commit()
        db.refresh(calibration)

        return calibration

    except ValueError as error:
        db.rollback()
        raise HTTPException(
            status_code=422,
            detail=str(error)
        )

    except IntegrityError:
        db.rollback()
        raise HTTPException(
            status_code=409,
            detail=(
                "A conflicting active calibration exists. "
                "Please retry the calibration registration."
            )
        )

    except Exception:
        db.rollback()
        logger.exception("Calibration registration failed")
        raise HTTPException(
            status_code=500,
            detail="Could not register calibration"
        )


@router.get(
    "/{device_id}",
    response_model=list[CalibrationResponse]
)
def get_device_calibrations(
    device_id: str,
    db: Session = Depends(get_db)
):
    calibrations = (
        db.query(SensorCalibration)
        .filter(
            SensorCalibration.device_id == device_id
        )
        .order_by(
            SensorCalibration.sensor_type,
            SensorCalibration.calibration_version.desc()
        )
        .all()
    )

    return calibrations
