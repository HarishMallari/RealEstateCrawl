"""
Social / Messaging sourced property listing model.
Stores property data extracted from Telegram, WhatsApp, Facebook, Instagram,
Twitter/X, Reddit, YouTube, and other informal channels.
"""
import uuid
from datetime import datetime
from sqlalchemy import (
    Column, String, Float, Integer, DateTime, Text, Boolean,
    ForeignKey, Index, JSON, Enum as SAEnum, UniqueConstraint,
)
from sqlalchemy.orm import relationship
from app.database import Base
import enum


class SocialSource(str, enum.Enum):
    TELEGRAM = "telegram"
    WHATSAPP = "whatsapp"
    FACEBOOK_GROUP = "facebook_group"
    FACEBOOK_MARKETPLACE = "facebook_marketplace"
    INSTAGRAM = "instagram"
    TWITTER = "twitter"
    REDDIT = "reddit"
    YOUTUBE = "youtube"
    OLX = "olx"
    QUIKR_CLASSIFIEDS = "quikr_classifieds"
    CHAT_EXPORT = "chat_export"
    OTHER = "other"


class DataConfidence(str, enum.Enum):
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"


class SocialListing(Base):
    """Property listing extracted from social media / messaging channels."""
    __tablename__ = "social_listings"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Source tracking
    source_platform = Column(SAEnum(SocialSource), nullable=False, index=True)
    source_group = Column(String(500), nullable=True)
    source_url = Column(Text, nullable=True)
    source_message_id = Column(String(255), nullable=True)
    posted_by = Column(String(255), nullable=True)
    posted_at = Column(DateTime, nullable=True)

    # Extracted property data
    price = Column(Float, nullable=True)
    price_per_sqft = Column(Float, nullable=True)
    area_sqft = Column(Float, nullable=True)
    bhk_type = Column(String(20), nullable=True, index=True)
    property_type = Column(String(50), nullable=True)
    possession_status = Column(String(50), nullable=True)
    locality = Column(String(255), nullable=True)
    all_localities = Column(JSON, default=list)  # all matched locality names
    zone = Column(String(20), nullable=True, index=True)

    # Contact info
    listed_by = Column(String(20), nullable=True)  # owner / broker / unknown
    contact_name = Column(String(255), nullable=True)
    contact_phone = Column(String(20), nullable=True)

    # Raw data
    raw_text = Column(Text, nullable=True)
    extracted_data = Column(JSON, default=dict)  # full extractor output
    images = Column(JSON, default=list)  # list of image URLs

    # Quality / confidence
    confidence = Column(SAEnum(DataConfidence), nullable=False, default=DataConfidence.LOW)
    is_spam = Column(Boolean, default=False, index=True)
    is_duplicate = Column(Boolean, default=False, index=True)
    duplicate_of_id = Column(String(36), nullable=True)

    # Dedup
    fingerprint = Column(String(64), nullable=True, index=True)

    # Linked property (if matched to a formal listing)
    linked_property_id = Column(String(36), ForeignKey("properties.id"), nullable=True)
    linked_property = relationship("Property", foreign_keys=[linked_property_id])

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        Index("ix_social_listings_source_group", "source_platform", "source_group"),
        Index("ix_social_listings_locality", "locality"),
        Index("ix_social_listings_confidence", "confidence"),
        Index("ix_social_listings_posted_at", "posted_at"),
    )


class SocialChannelConfig(Base):
    """Configuration for monitored social channels / groups."""
    __tablename__ = "social_channel_configs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    platform = Column(SAEnum(SocialSource), nullable=False)
    channel_name = Column(String(500), nullable=False)
    channel_id = Column(String(255), nullable=True)  # Telegram chat_id, FB group id, etc.
    channel_url = Column(Text, nullable=True)
    is_active = Column(Boolean, default=True, index=True)
    last_checked_at = Column(DateTime, nullable=True)
    last_message_id = Column(String(255), nullable=True)  # watermark for incremental reads
    total_messages_processed = Column(Integer, default=0)
    total_listings_extracted = Column(Integer, default=0)
    config_data = Column(JSON, default=dict)  # platform-specific config
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint("platform", "channel_id", name="uq_social_channel"),
        Index("ix_social_channel_active", "platform", "is_active"),
    )
