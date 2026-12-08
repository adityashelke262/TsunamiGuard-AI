"""Safe loading and inference boundary for locally stored model artifacts.

Only artifacts whose metadata explicitly identifies their data origin are
accepted.  Synthetic artifacts may be used to exercise this code path, but are
never eligible to create an operational alert.
"""

from __future__ import annotations

from functools import lru_cache
from math import isfinite
from pathlib import Path
from typing import Any

import joblib
import pandas as pd

from app.models.ai_prediction import AIPrediction
from app.models.processed_feature import ProcessedFeature


MODEL_PATH = Path(__file__).resolve().parents[2] / "models" / "decision_tree.joblib"

# Model-column name: ProcessedFeature attribute.  This is the sole conversion
# point between persistent live features and the training dataset contract.
FEATURE_ATTRIBUTE_MAP = {
    "pressure_deviation_hpa": "pressure_deviation",
    "pressure_rate_hpa_per_second": "pressure_rate",
    "water_level_change_cm": "water_level_change",
    "water_level_rate_cm_per_second": "water_level_rate",
    "acceleration_rms": "acceleration_rms",
    "acceleration_peak": "acceleration_peak",
    "acceleration_std": "acceleration_std",
    "dominant_frequency_x_hz": "dominant_frequency_x_hz",
    "dominant_frequency_y_hz": "dominant_frequency_y_hz",
    "dominant_frequency_z_hz": "dominant_frequency_z_hz",
    "acceleration_sample_count": "acceleration_sample_count",
}


class ModelArtifactError(ValueError):
    """Raised when a local artifact does not meet the inference contract."""


def load_model_artifact(model_path: str = str(MODEL_PATH)) -> dict[str, Any]:
    """Load the current artifact, refreshing automatically after replacement."""
    path = Path(model_path)
    if not path.is_file():
        raise FileNotFoundError(f"Model artifact does not exist: {path}")
    return _load_model_artifact(str(path.resolve()), path.stat().st_mtime_ns)


@lru_cache(maxsize=2)
def _load_model_artifact(model_path: str, modification_time_ns: int) -> dict[str, Any]:
    """Load and validate the model payload saved by the training script."""
    del modification_time_ns
    try:
        artifact = joblib.load(model_path)
    except Exception as error:
        raise ModelArtifactError("Model artifact could not be read.") from error
    required = {"model", "feature_columns", "target_column", "data_origin"}
    if not isinstance(artifact, dict) or required - set(artifact):
        raise ModelArtifactError("Model artifact has an invalid metadata contract.")

    feature_columns = artifact["feature_columns"]
    if feature_columns != list(FEATURE_ATTRIBUTE_MAP):
        raise ModelArtifactError("Model artifact feature order does not match the live adapter.")
    if artifact["data_origin"] not in {"synthetic_test_only", "approved_real_sensor_data"}:
        raise ModelArtifactError("Model artifact data origin is not permitted.")
    return artifact


def build_model_input(feature: ProcessedFeature) -> tuple[pd.DataFrame | None, list[str]]:
    """Create one ordered model row or report unavailable/non-finite features."""
    values: dict[str, float | int] = {}
    missing: list[str] = []
    for model_column, attribute_name in FEATURE_ATTRIBUTE_MAP.items():
        value = getattr(feature, attribute_name)
        if value is None or not isfinite(value):
            missing.append(model_column)
        else:
            values[model_column] = value

    if missing:
        return None, missing
    return pd.DataFrame([values], columns=list(FEATURE_ATTRIBUTE_MAP)), []


def infer_and_store(
    *,
    sensor_reading_id: int,
    feature: ProcessedFeature,
    model_path: Path = MODEL_PATH,
) -> tuple[AIPrediction | None, dict[str, Any]]:
    """Run one prediction, or abstain without persisting an incomplete result."""
    model_input, missing_features = build_model_input(feature)
    if missing_features:
        return None, {"status": "ABSTAINED", "missing_features": missing_features}

    try:
        artifact = load_model_artifact(str(model_path))
    except FileNotFoundError:
        return None, {"status": "MODEL_UNAVAILABLE"}
    except ModelArtifactError:
        return None, {"status": "MODEL_INVALID"}

    model = artifact["model"]
    predicted_class = str(model.predict(model_input)[0])
    probabilities = {
        str(label): float(probability)
        for label, probability in zip(model.classes_, model.predict_proba(model_input)[0])
    }
    tree_path = model.decision_path(model_input).indices.tolist()
    prediction = AIPrediction(
        sensor_reading_id=sensor_reading_id,
        feature_id=feature.id,
        predicted_class=predicted_class,
        probabilities=probabilities,
        decision_path={"tree_node_ids": tree_path},
        model_version=artifact.get("model_version", "unversioned"),
    )
    return prediction, {
        "status": "PREDICTED",
        "data_origin": artifact["data_origin"],
        # Synthetic test artifacts can exercise persistence, never alerting.
        "alert_eligible": (
            artifact["data_origin"] == "approved_real_sensor_data"
            and artifact.get("deployment_approved") is True
        ),
    }
