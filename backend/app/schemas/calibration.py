
from datetime import datetime
from typing import Any, Optional

from pydantic import BaseModel, Field, ConfigDict


class CalibrationCreate(BaseModel):
    model_config = ConfigDict(extra="forbid")

    device_id: str = Field(min_length=1, max_length=100)

    sensor_type: str = Field(min_length=1, max_length=50)

    calibration_data: dict[str, Any]

    measurement_unit: str = Field(min_length=1, max_length=30)

    calibration_method: str = Field(min_length=1, max_length=100)

    reference_value: Optional[float] = None

    notes: Optional[str] = Field(default=None, max_length=500)


class CalibrationResponse(BaseModel):
    id: int
    device_id: str
    sensor_type: str
    calibration_version: int
    calibration_data: dict[str, Any]
    measurement_unit: Optional[str]
    calibration_method: Optional[str]
    is_active: bool
    reference_value: Optional[float]
    notes: Optional[str]
    calibrated_at: Optional[datetime]

    model_config = ConfigDict(from_attributes=True)
