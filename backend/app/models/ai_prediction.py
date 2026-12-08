
from sqlalchemy import Column, Integer, String, Float, ForeignKey, JSON, DateTime
from sqlalchemy.sql import func

from app.database.connection import Base


class AIPrediction(Base):

    __tablename__ = "ai_predictions"

    id = Column(Integer, primary_key=True, index=True)

    sensor_reading_id = Column(
        Integer,
        ForeignKey("sensor_readings.id"),
        nullable=False
    )

    feature_id = Column(
        Integer,
        ForeignKey("processed_features.id"),
        nullable=True
    )

    predicted_class = Column(String(50), nullable=False)

    probabilities = Column(JSON, nullable=True)

    decision_path = Column(JSON, nullable=True)

    model_version = Column(String(50))

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
