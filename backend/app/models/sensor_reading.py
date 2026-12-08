
from sqlalchemy import (
    Column,
    DateTime,
    Integer,
    String,
    Float,
    JSON
)
from sqlalchemy.sql import func

from app.database.connection import Base


class SensorReading(Base):

    __tablename__ = "sensor_readings"

    # Primary key
    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    # ESP32 device identification
    device_id = Column(
        String(100),
        nullable=False,
        index=True
    )

    # ------------------------------------------
    # MS5837 - Pressure and temperature
    # ------------------------------------------

    pressure_hpa = Column(
        Float,
        nullable=True
    )

    water_temperature_c = Column(
        Float,
        nullable=True
    )

    # ------------------------------------------
    # ADXL355 - Acceleration
    # ------------------------------------------

    acceleration_x = Column(
        Float,
        nullable=True
    )

    acceleration_y = Column(
        Float,
        nullable=True
    )

    acceleration_z = Column(
        Float,
        nullable=True
    )

    acceleration_sampling_hz = Column(
        Float,
        nullable=True
    )

    # ------------------------------------------
    # Water-level sensor
    # ------------------------------------------

    water_level_cm = Column(
        Float,
        nullable=True
    )

    # ------------------------------------------
    # GPS module
    # ------------------------------------------

    latitude = Column(
        Float,
        nullable=True
    )

    longitude = Column(
        Float,
        nullable=True
    )

    gps_accuracy = Column(
        Float,
        nullable=True
    )

    # ------------------------------------------
    # Original incoming sensor packet
    # ------------------------------------------

    raw_payload = Column(
        JSON,
        nullable=True
    )

# ------------------------------------------
# SENSOR DATA QUALITY
# ------------------------------------------

    quality_status = Column(
        String(20),
        nullable=False,
        default="PENDING"
    )   

    quality_flags = Column(
        JSON,
        nullable=True
    )

    transmission_delay_seconds = Column(
        Float,
        nullable=True
    )
    # ------------------------------------------
    # Timestamps
    # ------------------------------------------

    measured_at = Column(
        DateTime(timezone=True),
        nullable=True
    )

    received_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
