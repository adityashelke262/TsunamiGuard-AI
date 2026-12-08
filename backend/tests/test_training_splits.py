"""Tests for the quality-gate/ML split policy."""

import sys
from pathlib import Path


sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))

from train_decision_tree import (
    DEFAULT_DATASET_PATH,
    load_dataset,
    split_prediction_eligible_dataset,
)


def test_sensor_fault_rows_are_excluded_from_model_partitions():
    partitions = split_prediction_eligible_dataset(load_dataset(DEFAULT_DATASET_PATH))

    assert {name: len(features) for name, (features, _) in partitions.items()} == {
        "train": 2560,
        "validation": 320,
        "test": 320,
    }
    assert all("SENSOR_FAULT" not in set(labels) for _, labels in partitions.values())
