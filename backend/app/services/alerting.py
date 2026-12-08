"""Persist non-siren alerts only for explicitly approved model artifacts."""

from typing import Any

from app.models.ai_prediction import AIPrediction
from app.models.alert import Alert


def create_alert_from_prediction(
    prediction: AIPrediction,
    inference_result: dict[str, Any],
) -> Alert | None:
    """Create a passive alert only when the deployment contract permits it.

    A synthetic fixture must never create an alert.  A future real-data artifact
    must explicitly opt in through its reviewed deployment metadata; sirens are
    never requested by this function.
    """
    if not inference_result.get("alert_eligible", False):
        return None
    if prediction.predicted_class != "HIGH_RISK":
        return None

    return Alert(
        prediction_id=prediction.id,
        severity="HIGH",
        message="Model reported a high-risk pattern; human review is required.",
        action_type="alert_only",
        siren_requested=False,
        siren_status="not_applicable",
    )
