"""Create a deterministic, synthetic fixture for TsunamiGuard pipeline tests.

This is deliberately not a scientific tsunami simulator and must never be merged
with source-backed or deployed-sensor data.
"""

from __future__ import annotations

import csv
import json
import random
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path


RANDOM_SEED = 20261207
OUTPUT_DIR = Path(__file__).resolve().parents[1] / "data" / "testing_synthetic"
CSV_PATH = OUTPUT_DIR / "synthetic_sensor_feature_test_data.csv"
METADATA_PATH = OUTPUT_DIR / "synthetic_sensor_feature_test_data.metadata.json"

SCENARIOS = (
    ("NORMAL", "normal_background", "GOOD", "PREDICT", 2_000),
    ("DISTURBANCE", "weather_or_vibration_disturbance", "GOOD", "PREDICT", 1_000),
    ("SENSOR_FAULT", "simulated_sensor_or_transmission_fault", "DEGRADED", "REJECT_QUALITY", 400),
    ("HIGH_RISK_SIMULATED", "simulated_high_risk_pattern", "GOOD", "PREDICT", 200),
)

FIELDNAMES = (
    "test_record_id",
    "data_origin",
    "device_id",
    "site_id",
    "measured_at_utc",
    "dataset_split",
    "quality_status",
    "transmission_delay_seconds",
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
    "scenario",
    "expected_label",
    "expected_pre_inference_action",
)


def clamp(value: float, lower: float, upper: float) -> float:
    return max(lower, min(upper, value))


def rounded(value: float) -> float:
    return round(value, 6)


def sample_features(rng: random.Random, label: str) -> dict[str, float | int]:
    if label == "NORMAL":
        rms = clamp(rng.gauss(0.035, 0.012), 0.005, 0.09)
        return {
            "pressure_deviation_hpa": rng.gauss(0, 0.25),
            "pressure_rate_hpa_per_second": rng.gauss(0, 0.004),
            "water_level_change_cm": rng.gauss(0, 0.18),
            "water_level_rate_cm_per_second": rng.gauss(0, 0.003),
            "acceleration_rms": rms,
            "acceleration_peak": rms * rng.uniform(1.6, 3.0),
            "acceleration_std": rms * rng.uniform(0.35, 0.8),
            "dominant_frequency_x_hz": rng.uniform(0.1, 1.2),
            "dominant_frequency_y_hz": rng.uniform(0.1, 1.2),
            "dominant_frequency_z_hz": rng.uniform(0.1, 1.2),
            "acceleration_sample_count": rng.randint(120, 240),
        }

    if label == "DISTURBANCE":
        rms = rng.uniform(0.08, 0.65)
        return {
            "pressure_deviation_hpa": rng.choice((-1, 1)) * rng.uniform(0.25, 2.5),
            "pressure_rate_hpa_per_second": rng.choice((-1, 1)) * rng.uniform(0.004, 0.05),
            "water_level_change_cm": rng.choice((-1, 1)) * rng.uniform(0.3, 3.0),
            "water_level_rate_cm_per_second": rng.choice((-1, 1)) * rng.uniform(0.004, 0.07),
            "acceleration_rms": rms,
            "acceleration_peak": rms * rng.uniform(2.0, 4.5),
            "acceleration_std": rms * rng.uniform(0.45, 1.05),
            "dominant_frequency_x_hz": rng.uniform(0.3, 5.0),
            "dominant_frequency_y_hz": rng.uniform(0.3, 5.0),
            "dominant_frequency_z_hz": rng.uniform(0.3, 5.0),
            "acceleration_sample_count": rng.randint(100, 240),
        }

    if label == "SENSOR_FAULT":
        rms = rng.uniform(0.0, 0.03)
        return {
            "pressure_deviation_hpa": rng.choice((-1, 1)) * rng.uniform(0, 0.4),
            "pressure_rate_hpa_per_second": rng.choice((-1, 1)) * rng.uniform(0, 0.01),
            "water_level_change_cm": rng.choice((-1, 1)) * rng.uniform(0, 0.3),
            "water_level_rate_cm_per_second": rng.choice((-1, 1)) * rng.uniform(0, 0.01),
            "acceleration_rms": rms,
            "acceleration_peak": rms * rng.uniform(1.0, 2.0),
            "acceleration_std": rms * rng.uniform(0.1, 0.5),
            "dominant_frequency_x_hz": rng.uniform(0.0, 0.3),
            "dominant_frequency_y_hz": rng.uniform(0.0, 0.3),
            "dominant_frequency_z_hz": rng.uniform(0.0, 0.3),
            "acceleration_sample_count": rng.randint(2, 9),
        }

    if label == "HIGH_RISK_SIMULATED":
        rms = rng.uniform(0.45, 2.2)
        return {
            "pressure_deviation_hpa": rng.choice((-1, 1)) * rng.uniform(2.5, 12.0),
            "pressure_rate_hpa_per_second": rng.choice((-1, 1)) * rng.uniform(0.04, 0.22),
            "water_level_change_cm": rng.choice((-1, 1)) * rng.uniform(4.0, 40.0),
            "water_level_rate_cm_per_second": rng.choice((-1, 1)) * rng.uniform(0.06, 0.7),
            "acceleration_rms": rms,
            "acceleration_peak": rms * rng.uniform(2.0, 4.2),
            "acceleration_std": rms * rng.uniform(0.5, 1.1),
            "dominant_frequency_x_hz": rng.uniform(0.05, 2.0),
            "dominant_frequency_y_hz": rng.uniform(0.05, 2.0),
            "dominant_frequency_z_hz": rng.uniform(0.05, 2.0),
            "acceleration_sample_count": rng.randint(150, 240),
        }

    raise ValueError(f"Unsupported label: {label}")


def choose_split(index: int) -> str:
    remainder = index % 10
    if remainder == 0:
        return "test"
    if remainder == 1:
        return "validation"
    return "train"


def main() -> None:
    rng = random.Random(RANDOM_SEED)
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    rows: list[dict[str, object]] = []
    start = datetime(2026, 1, 1, tzinfo=timezone.utc)
    record_number = 1

    for label, scenario, quality_status, action, count in SCENARIOS:
        for _ in range(count):
            features = sample_features(rng, label)
            measured_at = start + timedelta(seconds=30 * record_number)
            row = {
                "test_record_id": f"SYN-{record_number:05d}",
                "data_origin": "synthetic_test_only",
                "device_id": f"TEST-DEVICE-{1 + (record_number % 3):02d}",
                "site_id": "TEST-SITE-NOT-A-REAL-LOCATION",
                "measured_at_utc": measured_at.isoformat(),
                "dataset_split": choose_split(record_number),
                "quality_status": quality_status,
                "transmission_delay_seconds": rounded(rng.uniform(0.1, 3.0) if quality_status == "GOOD" else rng.uniform(301.0, 900.0)),
                "scenario": scenario,
                "expected_label": label,
                "expected_pre_inference_action": action,
            }
            row.update({key: rounded(value) if isinstance(value, float) else value for key, value in features.items()})
            rows.append(row)
            record_number += 1

    with CSV_PATH.open("w", newline="", encoding="utf-8") as csv_file:
        writer = csv.DictWriter(csv_file, fieldnames=FIELDNAMES)
        writer.writeheader()
        writer.writerows(rows)

    metadata = {
        "data_origin": "synthetic_test_only",
        "random_seed": RANDOM_SEED,
        "record_count": len(rows),
        "class_counts": dict(Counter(row["expected_label"] for row in rows)),
        "intended_use": "Local feature, model-loading, quality-gate, and API integration tests only.",
        "prohibited_use": "Do not merge with real data, report model accuracy as real-world performance, or use for operational warning decisions.",
        "generation_script": "backend/scripts/generate_synthetic_testing_dataset.py",
    }
    METADATA_PATH.write_text(json.dumps(metadata, indent=2), encoding="utf-8")
    print(f"Wrote {len(rows)} synthetic test records to {CSV_PATH}")


if __name__ == "__main__":
    main()
