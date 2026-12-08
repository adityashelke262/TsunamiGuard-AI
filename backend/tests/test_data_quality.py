"""Regression tests for accelerometer inputs accepted by the API."""

import sys
from datetime import datetime, timezone
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.schemas.sensor import AccelerationData, AccelerationSample, SensorReadingCreate
from app.services.data_quality import evaluate_sensor_quality


def test_short_accelerometer_batch_is_degraded_not_feature_processed():
    packet = SensorReadingCreate(
        device_id="test-device",
        pressure_hpa=1000.0,
        water_temperature_c=20.0,
        water_level_cm=10.0,
        acceleration_sampling_hz=20.0,
        acceleration_samples=[AccelerationSample(x=0.0, y=0.0, z=0.0)] * 10,
        measured_at=datetime.now(timezone.utc),
    )

    result = evaluate_sensor_quality(packet)

    assert result["quality_status"] == "DEGRADED"
    assert "INSUFFICIENT_ACCELERATION_SAMPLES" in result["quality_flags"]


def test_sampling_frequency_at_nyquist_boundary_is_degraded():
    packet = SensorReadingCreate(
        device_id="test-device",
        pressure_hpa=1000.0,
        water_temperature_c=20.0,
        water_level_cm=10.0,
        acceleration_sampling_hz=10.0,
        acceleration_samples=[AccelerationSample(x=0.0, y=0.0, z=0.0)] * 16,
        measured_at=datetime.now(timezone.utc),
    )

    result = evaluate_sensor_quality(packet)

    assert result["quality_status"] == "DEGRADED"
    assert "INVALID_ACCELERATION_SAMPLING_FREQUENCY" in result["quality_flags"]


def test_single_acceleration_value_is_degraded_for_windowed_features():
    packet = SensorReadingCreate(
        device_id="test-device",
        pressure_hpa=1000.0,
        water_temperature_c=20.0,
        water_level_cm=10.0,
        acceleration=AccelerationData(x=0.0, y=0.0, z=0.0),
        measured_at=datetime.now(timezone.utc),
    )

    result = evaluate_sensor_quality(packet)

    assert result["quality_status"] == "DEGRADED"
    assert "INSUFFICIENT_ACCELERATION_SAMPLES" in result["quality_flags"]
