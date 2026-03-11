import uuid
from datetime import datetime
from sqlalchemy import (
    Column, String, Float, Integer, DateTime, Text, Boolean,
    ForeignKey, Index, JSON
)
from sqlalchemy.orm import relationship
from app.database import Base
from app.models.property import BangaloreZone, PropertyType
from sqlalchemy import Enum as SAEnum


class PricePrediction(Base):
    """Price predictions per locality and property type."""
    __tablename__ = "price_predictions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    locality_id = Column(String(36), ForeignKey("localities.id"), nullable=False)
    property_type = Column(SAEnum(PropertyType), nullable=True)
    bhk_type = Column(String(20), nullable=True)

    # Prediction details
    horizon_months = Column(Integer, nullable=False)  # 3, 6, or 12
    predicted_price_per_sqft = Column(Float, nullable=False)
    current_price_per_sqft = Column(Float, nullable=False)
    appreciation_pct = Column(Float, nullable=False)

    # Confidence interval
    confidence_lower = Column(Float, nullable=False)
    confidence_upper = Column(Float, nullable=False)
    confidence_level = Column(Float, default=0.95)  # 95% CI

    # Model info
    model_id = Column(String(36), ForeignKey("model_metadata.id"), nullable=True)
    prediction_date = Column(DateTime, default=datetime.utcnow, nullable=False)

    # Bangalore-specific factors used
    metro_impact_score = Column(Float, nullable=True)
    it_corridor_score = Column(Float, nullable=True)
    infra_pipeline_score = Column(Float, nullable=True)

    locality = relationship("Locality", back_populates="predictions")
    model = relationship("ModelMetadata")

    __table_args__ = (
        Index("ix_predictions_locality_horizon", "locality_id", "horizon_months"),
        Index("ix_predictions_date", "prediction_date"),
    )


class ModelMetadata(Base):
    """Tracks ML model versions and performance."""
    __tablename__ = "model_metadata"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    model_name = Column(String(100), nullable=False)
    model_type = Column(String(50), nullable=False)  # xgboost, prophet, ensemble
    version = Column(String(20), nullable=False)

    # Performance metrics
    mae = Column(Float, nullable=True)
    rmse = Column(Float, nullable=True)
    mape = Column(Float, nullable=True)
    r2_score = Column(Float, nullable=True)

    # Training details
    training_samples = Column(Integer, nullable=True)
    features_used = Column(JSON, default=list)
    hyperparameters = Column(JSON, default=dict)
    model_path = Column(String(500), nullable=True)  # path to saved model

    trained_at = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True)

    __table_args__ = (
        Index("ix_model_metadata_active", "is_active"),
    )
