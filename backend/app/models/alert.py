
from sqlalchemy import Column, Integer, String, Boolean, ForeignKey, Text, DateTime
from sqlalchemy.sql import func

from app.database.connection import Base


class Alert(Base):

    __tablename__ = "alerts"

    id = Column(Integer, primary_key=True, index=True)

    prediction_id = Column(
        Integer,
        ForeignKey("ai_predictions.id"),
        nullable=False
    )

    severity = Column(String(30), nullable=False)

    message = Column(Text, nullable=False)

    # alert_only or alert_siren
    action_type = Column(String(30), nullable=False)

    siren_requested = Column(Boolean, default=False)

    # pending, sent, acknowledged, failed, not_applicable
    siren_status = Column(
        String(30),
        default="not_applicable"
    )

    # active, acknowledged, resolved
    status = Column(String(30), default="active")

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
