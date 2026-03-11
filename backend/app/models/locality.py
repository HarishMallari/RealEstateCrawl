import uuid
from datetime import datetime
from sqlalchemy import (
    Column, String, Float, Integer, DateTime, Text, Boolean,
    ForeignKey, Index, JSON, UniqueConstraint
)
from sqlalchemy.orm import relationship
from app.database import Base
from app.models.property import BangaloreZone
from sqlalchemy import Enum as SAEnum


class Locality(Base):
    """Canonical Bangalore locality master table."""
    __tablename__ = "localities"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    canonical_name = Column(String(255), nullable=False, unique=True)
    zone = Column(SAEnum(BangaloreZone), nullable=False)
    pincode = Column(String(10), nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    # Infrastructure
    nearest_metro_station = Column(String(255), nullable=True)
    metro_distance_km = Column(Float, nullable=True)
    nearest_it_park = Column(String(255), nullable=True)
    it_park_distance_km = Column(Float, nullable=True)
    infrastructure_score = Column(Float, nullable=True)  # 0-100

    # Metadata
    description = Column(Text, nullable=True)
    major_landmarks = Column(JSON, default=list)
    upcoming_infra = Column(JSON, default=dict)  # metro, roads, etc.
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    aliases = relationship("LocalityAlias", back_populates="locality", cascade="all, delete-orphan")
    properties = relationship("Property", back_populates="locality")
    stats = relationship("LocalityStat", back_populates="locality", order_by="LocalityStat.computed_at.desc()")
    predictions = relationship("PricePrediction", back_populates="locality")

    __table_args__ = (
        Index("ix_localities_zone", "zone"),
    )


class LocalityAlias(Base):
    """Maps locality name variations to canonical names."""
    __tablename__ = "locality_aliases"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    alias_name = Column(String(255), nullable=False, index=True)
    locality_id = Column(String(36), ForeignKey("localities.id"), nullable=False)
    source = Column(String(50), nullable=True)  # which platform uses this alias

    locality = relationship("Locality", back_populates="aliases")

    __table_args__ = (
        UniqueConstraint("alias_name", name="uq_alias_name"),
    )


class LocalityStat(Base):
    """Aggregated statistics per locality, periodically computed."""
    __tablename__ = "locality_stats"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    locality_id = Column(String(36), ForeignKey("localities.id"), nullable=False)

    # Price stats
    avg_price_per_sqft = Column(Float, nullable=True)
    median_price_per_sqft = Column(Float, nullable=True)
    min_price_per_sqft = Column(Float, nullable=True)
    max_price_per_sqft = Column(Float, nullable=True)
    std_dev_price_per_sqft = Column(Float, nullable=True)

    # Absolute price stats
    avg_price = Column(Float, nullable=True)
    median_price = Column(Float, nullable=True)

    # Volume
    total_listings = Column(Integer, default=0)
    new_listings_count = Column(Integer, default=0)

    # Growth
    price_change_1m_pct = Column(Float, nullable=True)
    price_change_3m_pct = Column(Float, nullable=True)
    price_change_6m_pct = Column(Float, nullable=True)
    price_change_1y_pct = Column(Float, nullable=True)

    # Breakdown by type
    stats_by_bhk = Column(JSON, default=dict)
    stats_by_property_type = Column(JSON, default=dict)

    computed_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    locality = relationship("Locality", back_populates="stats")

    __table_args__ = (
        Index("ix_locality_stats_locality_date", "locality_id", "computed_at"),
    )
