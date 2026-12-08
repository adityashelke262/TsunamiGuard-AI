
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, Field, ConfigDict, field_validator


# --------------------------------------------------
# 1. Individual ADXL355 acceleration sample
# --------------------------------------------------

class AccelerationSample(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    x: float
    y: float
    z: float


# --------------------------------------------------
# 2. Single acceleration reading
# --------------------------------------------------

class AccelerationData(BaseModel):
    model_config = ConfigDict(allow_inf_nan=False)

    x: float
    y: float
    z: float


# --------------------------------------------------
# 3. GPS data
# --------------------------------------------------

class GPSData(BaseModel):

    latitude: float = Field(
        ge=-90,
        le=90
    )

    longitude: float = Field(
        ge=-180,
        le=180
    )

    accuracy: Optional[float] = Field(
        default=None,
        ge=0
    )


# --------------------------------------------------
# 4. Unified sensor input schema
# --------------------------------------------------

class SensorReadingCreate(BaseModel):

    model_config = ConfigDict(
        extra="forbid",
        allow_inf_nan=False,
    )

    # ESP32 device identification
    device_id: str = Field(
        min_length=1,
        max_length=100
    )

    # MS5837 pressure
    pressure_hpa: Optional[float] = Field(
        default=None,
        gt=0
    )

    # MS5837 temperature, if supported by the sensor
    water_temperature_c: Optional[float] = None

    # ADXL355 single reading
    acceleration: Optional[AccelerationData] = None

    # ADXL355 batch of samples
    acceleration_samples: Optional[list[AccelerationSample]] = Field(
        default=None,
        min_length=2,
        max_length=2000
    )

    # ADXL355 sampling frequency
    acceleration_sampling_hz: Optional[float] = Field(
        default=None,
        gt=0,
        le=1000
    )

    # Water-level sensor
    water_level_cm: Optional[float] = Field(
        default=None,
        ge=0
    )

    # GPS module
    gps: Optional[GPSData] = None

    # ESP32 measurement timestamp
    measured_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc)
    )

    @field_validator("measured_at")
    @classmethod
    def validate_timestamp(cls, value):

        if value.tzinfo is None or value.utcoffset() is None:
            raise ValueError(
                "measured_at must include a timezone, preferably UTC"
            )

        return value.astimezone(timezone.utc)


# --------------------------------------------------
# 5. Sensor API response
# --------------------------------------------------

class SensorReadingResponse(BaseModel):

    success: bool

    message: str

    reading_id: int

    device_id: str

    prediction_id: Optional[int] = None
    prediction_status: Optional[str] = None
