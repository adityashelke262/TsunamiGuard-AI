
from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    String,
    Float,
    Boolean,
    JSON
)

from sqlalchemy.sql import func

from app.database.connection import Base


class SensorCalibration(Base):

    __tablename__ = "sensor_calibrations"

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    # Device identification
    device_id = Column(
        String(100),
        nullable=False,
        index=True
    )

    # Sensor identification
    sensor_type = Column(
        String(50),
        nullable=False
    )

    # Calibration version
    calibration_version = Column(
        Integer,
        nullable=False,
        default=1
    )

    # Calibration coefficients
    calibration_data = Column(
        JSON,
        nullable=False
    )

    # Reference measurement
    reference_value = Column(
        Float,
        nullable=True
    )

    measurement_unit = Column(
        String(30),
        nullable=True
    )

    # Calibration method
    calibration_method = Column(
        String(100),
        nullable=True
    )

    # Calibration validity
    is_active = Column(
        Boolean,
        default=False,
        nullable=False
    )

    # Additional calibration information
    notes = Column(
        String(500),
        nullable=True
    )

    calibrated_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
