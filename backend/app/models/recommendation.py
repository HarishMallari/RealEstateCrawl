import uuid
from datetime import datetime
from sqlalchemy import (
    Column, String, Float, Integer, DateTime, Text, Boolean,
    ForeignKey, Index, JSON
)
from sqlalchemy.orm import relationship
from app.database import Base
from app.models.property import Platform
from sqlalchemy import Enum as SAEnum


class BuyScore(Base):
    """Buy recommendation score for each property listing."""
    __tablename__ = "buy_scores"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    property_id = Column(String(36), ForeignKey("properties.id"), nullable=False)

    # Overall score
    total_score = Column(Float, nullable=False)  # 0-100

    # Component scores (each 0-100, weighted)
    price_vs_market_score = Column(Float, nullable=True)
    appreciation_score = Column(Float, nullable=True)
    plot_value_score = Column(Float, nullable=True)
    amenity_score = Column(Float, nullable=True)
    platform_price_diff_score = Column(Float, nullable=True)
    rera_compliance_score = Column(Float, nullable=True)
    builder_reputation_score = Column(Float, nullable=True)
    transit_proximity_score = Column(Float, nullable=True)
    infrastructure_score = Column(Float, nullable=True)

    # Labels
    is_undervalued = Column(Boolean, default=False)
    is_overpriced = Column(Boolean, default=False)
    is_best_value = Column(Boolean, default=False)
    is_emerging_locality = Column(Boolean, default=False)

    # Timing recommendation
    buy_timing = Column(String(50), nullable=True)  # "buy_now", "wait_3m", "wait_6m"
    timing_reason = Column(Text, nullable=True)

    # Cross-platform comparison
    lowest_price_platform = Column(SAEnum(Platform), nullable=True)
    price_difference_pct = Column(Float, nullable=True)

    # Detail breakdown
    score_breakdown = Column(JSON, default=dict)

    computed_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    property = relationship("Property", back_populates="buy_scores")

    __table_args__ = (
        Index("ix_buy_scores_total", "total_score"),
        Index("ix_buy_scores_property", "property_id"),
        Index("ix_buy_scores_undervalued", "is_undervalued"),
    )


class MarketAlert(Base):
    """Alerts for significant market events."""
    __tablename__ = "market_alerts"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    alert_type = Column(String(50), nullable=False)  # price_drop, new_listing, trend_change
    severity = Column(String(20), nullable=False)  # info, warning, critical
    title = Column(String(500), nullable=False)
    description = Column(Text, nullable=True)
    locality_name = Column(String(255), nullable=True)
    related_property_id = Column(String(36), nullable=True)
    extra_data = Column(JSON, default=dict)
    created_at = Column(DateTime, default=datetime.utcnow)
    is_read = Column(Boolean, default=False)

    __table_args__ = (
        Index("ix_market_alerts_type", "alert_type"),
        Index("ix_market_alerts_created", "created_at"),
    )
