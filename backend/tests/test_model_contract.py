"""Regression tests for the live-feature/model contract."""

import sys
from pathlib import Path
from types import SimpleNamespace


sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.services.model_inference import build_model_input


def test_model_adapter_preserves_training_column_order():
    feature = SimpleNamespace(
        pressure_deviation=1.0,
        pressure_rate=0.1,
        water_level_change=2.0,
        water_level_rate=0.2,
        acceleration_rms=0.3,
        acceleration_peak=0.4,
        acceleration_std=0.05,
        dominant_frequency_x_hz=1.0,
        dominant_frequency_y_hz=1.1,
        dominant_frequency_z_hz=1.2,
        acceleration_sample_count=32,
    )

    model_input, missing = build_model_input(feature)

    assert missing == []
    assert list(model_input.columns) == [
        "pressure_deviation_hpa",
        "pressure_rate_hpa_per_second",
        "water_level_change_cm",
        "water_level_rate_cm_per_second",
        "acceleration_rms",
        "acceleration_peak",
        "acceleration_std",
        "dominant_frequency_x_hz",
        "dominant_frequency_y_hz",
        "dominant_frequency_z_hz",
        "acceleration_sample_count",
    ]


def test_model_adapter_abstains_when_a_live_feature_is_missing():
    feature = SimpleNamespace(
        pressure_deviation=None,
        pressure_rate=0.1,
        water_level_change=2.0,
        water_level_rate=0.2,
        acceleration_rms=0.3,
        acceleration_peak=0.4,
        acceleration_std=0.05,
        dominant_frequency_x_hz=1.0,
        dominant_frequency_y_hz=1.1,
        dominant_frequency_z_hz=1.2,
        acceleration_sample_count=32,
    )

    model_input, missing = build_model_input(feature)

    assert model_input is None
    assert missing == ["pressure_deviation_hpa"]
