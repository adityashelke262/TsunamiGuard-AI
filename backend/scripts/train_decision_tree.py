"""Prepare and (only when explicitly requested) train the synthetic Decision Tree.

This module is limited to the repository's synthetic testing fixture.  It is a
development/test aid, not a tsunami-warning model and must not be used for
operational alert decisions.

The input CSV already contains deterministic train, validation, and test
assignments.  Keeping those assignments fixed makes validation and final test
evaluation repeatable and prevents the test data from influencing training.
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
from typing import Any, Final

import pandas as pd


PROJECT_BACKEND_DIR: Final = Path(__file__).resolve().parents[1]
DEFAULT_DATASET_PATH: Final = (
    PROJECT_BACKEND_DIR
    / "data"
    / "testing_synthetic"
    / "synthetic_sensor_feature_test_data.csv"
)
DEFAULT_MODEL_PATH: Final = PROJECT_BACKEND_DIR / "models" / "decision_tree.joblib"

TARGET_COLUMN: Final = "expected_label"
SPLIT_COLUMN: Final = "dataset_split"
REQUIRED_SPLITS: Final = frozenset({"train", "validation", "test"})
PREDICTION_ACTION: Final = "PREDICT"
PREDICTION_QUALITY_STATUS: Final = "GOOD"

# These names correspond to the values emitted by feature_engineering.py.
# Identity, timing, scenario, quality, action, and target fields are intentionally
# excluded: they either leak the expected answer or are enforced before inference.
FEATURE_COLUMNS: Final = (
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
)


def load_dataset(dataset_path: Path = DEFAULT_DATASET_PATH) -> pd.DataFrame:
    """Load and validate the synthetic fixture before any model work."""
    frame = pd.read_csv(dataset_path)
    required_columns = set(FEATURE_COLUMNS) | {
        TARGET_COLUMN,
        SPLIT_COLUMN,
        "data_origin",
        "quality_status",
        "expected_pre_inference_action",
    }
    missing_columns = required_columns - set(frame.columns)
    if missing_columns:
        raise ValueError(f"Dataset is missing required columns: {sorted(missing_columns)}")

    if frame.empty:
        raise ValueError("Dataset has no records.")
    if not frame["data_origin"].eq("synthetic_test_only").all():
        raise ValueError("Only synthetic_test_only data may be used by this script.")
    if frame[list(FEATURE_COLUMNS)].isna().any().any():
        raise ValueError("Feature columns must not contain missing values.")
    if frame[TARGET_COLUMN].isna().any():
        raise ValueError("Target labels must not contain missing values.")

    unexpected_splits = set(frame[SPLIT_COLUMN].unique()) - REQUIRED_SPLITS
    missing_splits = REQUIRED_SPLITS - set(frame[SPLIT_COLUMN].unique())
    if unexpected_splits or missing_splits:
        raise ValueError(
            "Dataset splits must be exactly train, validation, and test; "
            f"missing={sorted(missing_splits)}, unexpected={sorted(unexpected_splits)}"
        )
    return frame


def split_dataset(frame: pd.DataFrame) -> dict[str, tuple[pd.DataFrame, pd.Series]]:
    """Return fixed train, validation, and test feature/label partitions."""
    partitions: dict[str, tuple[pd.DataFrame, pd.Series]] = {}
    for split_name in sorted(REQUIRED_SPLITS):
        split_frame = frame.loc[frame[SPLIT_COLUMN] == split_name]
        if split_frame.empty:
            raise ValueError(f"The {split_name!r} split has no rows.")
        partitions[split_name] = (
            split_frame.loc[:, list(FEATURE_COLUMNS)].copy(),
            split_frame.loc[:, TARGET_COLUMN].copy(),
        )
    return partitions


def split_prediction_eligible_dataset(
    frame: pd.DataFrame,
) -> dict[str, tuple[pd.DataFrame, pd.Series]]:
    """Split only rows that would pass the production quality gate.

    ``SENSOR_FAULT`` records stay in the fixture for testing quality rejection;
    they never reach the model because production generates no features for
    degraded readings.
    """
    eligible = frame.loc[
        (frame["quality_status"] == PREDICTION_QUALITY_STATUS)
        & (frame["expected_pre_inference_action"] == PREDICTION_ACTION)
    ].copy()
    if eligible.empty:
        raise ValueError("Dataset has no rows eligible for model prediction.")

    partitions = split_dataset(eligible)
    for split_name, (_, labels) in partitions.items():
        if "SENSOR_FAULT" in set(labels):
            raise ValueError(f"{split_name} contains a rejected sensor-fault label.")
    return partitions


def build_model() -> Any:
    """Create an unfit, deterministic baseline Decision Tree classifier."""
    from sklearn.tree import DecisionTreeClassifier

    return DecisionTreeClassifier(
        criterion="gini",
        max_depth=6,
        min_samples_leaf=5,
        class_weight="balanced",
        random_state=20261207,
    )


def train_and_save_model(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    model_path: Path = DEFAULT_MODEL_PATH,
) -> None:
    """Fit only on the train split and persist the model with its feature order.

    Validation and test rows are deliberately not evaluated or used here.  They
    remain untouched for the separate review and evaluation phase.
    """
    partitions = split_prediction_eligible_dataset(load_dataset(dataset_path))
    train_features, train_labels = partitions["train"]
    model = build_model()
    model.fit(train_features, train_labels)

    model_path.parent.mkdir(parents=True, exist_ok=True)
    import joblib

    joblib.dump(
        {
            "model": model,
            "feature_columns": list(FEATURE_COLUMNS),
            "target_column": TARGET_COLUMN,
            "data_origin": "synthetic_test_only",
            "model_version": "synthetic-decision-tree-v1",
            "deployment_approved": False,
        },
        model_path,
    )


def evaluate_saved_model(
    dataset_path: Path = DEFAULT_DATASET_PATH,
    model_path: Path = DEFAULT_MODEL_PATH,
) -> dict[str, dict[str, object]]:
    """Evaluate a saved artifact on held-out, prediction-eligible partitions."""
    import joblib
    from sklearn.metrics import accuracy_score, classification_report, confusion_matrix

    artifact = joblib.load(model_path)
    if artifact.get("data_origin") != "synthetic_test_only":
        raise ValueError("This evaluation command is restricted to the synthetic fixture.")
    if artifact.get("feature_columns") != list(FEATURE_COLUMNS):
        raise ValueError("Saved model feature order does not match the current contract.")

    model = artifact["model"]
    results: dict[str, dict[str, object]] = {}
    for split_name in ("validation", "test"):
        features, labels = split_prediction_eligible_dataset(load_dataset(dataset_path))[split_name]
        predictions = model.predict(features)
        label_order = list(model.classes_)
        results[split_name] = {
            "record_count": len(labels),
            "accuracy": float(accuracy_score(labels, predictions)),
            "labels": label_order,
            "confusion_matrix": confusion_matrix(
                labels, predictions, labels=label_order
            ).tolist(),
            "classification_report": classification_report(
                labels,
                predictions,
                labels=label_order,
                output_dict=True,
                zero_division=0,
            ),
        }
    return results


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", type=Path, default=DEFAULT_DATASET_PATH)
    parser.add_argument("--model-output", type=Path, default=DEFAULT_MODEL_PATH)
    action_group = parser.add_mutually_exclusive_group()
    action_group.add_argument(
        "--train",
        action="store_true",
        help="Fit on the train split and save an artifact. Omit to inspect splits only.",
    )
    action_group.add_argument(
        "--evaluate",
        action="store_true",
        help="Evaluate the saved model on held-out validation and test splits.",
    )
    args = parser.parse_args()

    frame = load_dataset(args.dataset)
    all_split_sizes = {
        name: len(features)
        for name, (features, _) in split_dataset(frame).items()
    }
    eligible_split_sizes = {
        name: len(features)
        for name, (features, _) in split_prediction_eligible_dataset(frame).items()
    }
    print(f"Prepared fixture splits: {all_split_sizes}")
    print(f"Prepared model-eligible splits: {eligible_split_sizes}")

    if args.evaluate:
        print(json.dumps(evaluate_saved_model(args.dataset, args.model_output), indent=2))
        return

    if not args.train:
        print("No model was trained. Re-run with --train after review and approval.")
        return

    train_and_save_model(args.dataset, args.model_output)
    print(f"Saved Decision Tree model to {args.model_output}")


if __name__ == "__main__":
    main()
