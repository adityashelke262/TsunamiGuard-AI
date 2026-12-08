
from sqlalchemy import Column, Integer, Float, ForeignKey, DateTime
from sqlalchemy.sql import func

from app.database.connection import Base


class ProcessedFeature(Base):

    __tablename__ = "processed_features"

    id = Column(Integer, primary_key=True, index=True)

    sensor_reading_id = Column(
        Integer,
        ForeignKey("sensor_readings.id"),
        nullable=False,
        index=True
    )

    # Pressure features
    pressure_deviation = Column(Float)
    pressure_rate = Column(Float)

    # Accelerometer statistical features
    acceleration_rms = Column(Float)
    acceleration_peak = Column(Float)
    acceleration_std = Column(Float)

    # Accelerometer frequency-domain features
    dominant_frequency_x_hz = Column(Float)
    dominant_frequency_y_hz = Column(Float)
    dominant_frequency_z_hz = Column(Float)

    # Accelerometer processing metadata
    acceleration_sample_count = Column(Integer)

    # Water-level features
    water_level_change = Column(Float)
    water_level_rate = Column(Float)

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
