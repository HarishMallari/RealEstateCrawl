import uuid
from datetime import datetime
from sqlalchemy import (
    Column, String, Float, Integer, DateTime, Text, Boolean,
    ForeignKey, Index, Enum as SAEnum, JSON, UniqueConstraint
)
from sqlalchemy.orm import relationship
from app.database import Base
import enum


class PropertyType(str, enum.Enum):
    APARTMENT = "apartment"
    VILLA = "villa"
    INDEPENDENT_HOUSE = "independent_house"
    PLOT = "plot"
    PENTHOUSE = "penthouse"
    ROW_HOUSE = "row_house"
    STUDIO = "studio"
    OTHER = "other"


class FurnishingStatus(str, enum.Enum):
    UNFURNISHED = "unfurnished"
    SEMI_FURNISHED = "semi_furnished"
    FULLY_FURNISHED = "fully_furnished"
    UNKNOWN = "unknown"


class PossessionStatus(str, enum.Enum):
    READY_TO_MOVE = "ready_to_move"
    UNDER_CONSTRUCTION = "under_construction"
    UPCOMING = "upcoming"
    UNKNOWN = "unknown"


class ListingType(str, enum.Enum):
    SALE = "sale"
    RENT = "rent"
    RESALE = "resale"


class ListedBy(str, enum.Enum):
    OWNER = "owner"
    BROKER = "broker"
    BUILDER = "builder"


class BangaloreZone(str, enum.Enum):
    NORTH = "north"
    SOUTH = "south"
    EAST = "east"
    WEST = "west"
    CENTRAL = "central"


class Platform(str, enum.Enum):
    NINETY_NINE_ACRES = "99acres"
    HOUSING = "housing"
    NOBROKER = "nobroker"
    MAGICBRICKS = "magicbricks"
    COMMONFLOOR = "commonfloor"
    SQUAREYARDS = "squareyards"
    PROPTIGER = "proptiger"
    ROOFANDFLOOR = "roofandfloor"
    SULEKHA = "sulekha"
    QUIKR = "quikr"
    MAKAAN = "makaan"
    NESTAWAY = "nestaway"
    RERA_KARNATAKA = "rera_karnataka"


class RawListing(Base):
    """Stores raw scraped data before cleaning/normalization."""
    __tablename__ = "raw_listings"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    platform = Column(SAEnum(Platform), nullable=False, index=True)
    platform_listing_id = Column(String(255), nullable=True)
    url = Column(Text, nullable=True)
    raw_data = Column(JSON, nullable=False)
    scraped_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    processed = Column(Boolean, default=False, index=True)
    processing_errors = Column(Text, nullable=True)
    property_id = Column(String(36), ForeignKey("properties.id"), nullable=True)

    property = relationship("Property", back_populates="raw_listings")

    __table_args__ = (
        UniqueConstraint("platform", "platform_listing_id", name="uq_platform_listing"),
        Index("ix_raw_listings_scraped_at", "scraped_at"),
    )


class Property(Base):
    """Cleaned and normalized property listing."""
    __tablename__ = "properties"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Pricing
    price = Column(Float, nullable=True)
    price_per_sqft = Column(Float, nullable=True)
    listing_type = Column(SAEnum(ListingType), default=ListingType.SALE, index=True)

    # Area measurements
    plot_size_sqft = Column(Float, nullable=True)
    carpet_area_sqft = Column(Float, nullable=True)
    super_buildup_area_sqft = Column(Float, nullable=True)

    # Location
    locality_id = Column(String(36), ForeignKey("localities.id"), nullable=True)
    zone = Column(SAEnum(BangaloreZone), nullable=True, index=True)
    address = Column(Text, nullable=True)
    latitude = Column(Float, nullable=True)
    longitude = Column(Float, nullable=True)

    # Property details
    bhk_type = Column(String(20), nullable=True, index=True)
    property_type = Column(SAEnum(PropertyType), nullable=True, index=True)
    furnishing = Column(SAEnum(FurnishingStatus), default=FurnishingStatus.UNKNOWN)
    possession_status = Column(SAEnum(PossessionStatus), default=PossessionStatus.UNKNOWN)
    possession_date = Column(DateTime, nullable=True)
    floor_number = Column(Integer, nullable=True)
    total_floors = Column(Integer, nullable=True)
    facing = Column(String(20), nullable=True)

    # Builder & compliance
    builder_name = Column(String(255), nullable=True, index=True)
    project_name = Column(String(255), nullable=True)
    rera_id = Column(String(100), nullable=True, index=True)
    rera_registered = Column(Boolean, default=False)

    # Agent / Owner info
    listed_by = Column(SAEnum(ListedBy), default=ListedBy.BROKER)
    broker_name = Column(String(255), nullable=True, index=True)
    agency_name = Column(String(255), nullable=True)
    contact_phone = Column(String(20), nullable=True)

    # Amenities & features (JSON instead of ARRAY for SQLite compat)
    amenities = Column(JSON, default=list)
    nearby_landmarks = Column(JSON, default=dict)
    description = Column(Text, nullable=True)

    # Source tracking
    primary_source = Column(SAEnum(Platform), nullable=False, index=True)
    source_url = Column(Text, nullable=True)
    listing_date = Column(DateTime, nullable=True)
    last_seen_date = Column(DateTime, default=datetime.utcnow)
    is_active = Column(Boolean, default=True, index=True)

    # Deduplication
    fingerprint = Column(String(64), nullable=True, unique=True)

    # Timestamps
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # Relationships
    locality = relationship("Locality", back_populates="properties")
    raw_listings = relationship("RawListing", back_populates="property")
    price_history = relationship("PriceHistory", back_populates="property", order_by="PriceHistory.recorded_at")
    buy_scores = relationship("BuyScore", back_populates="property")

    __table_args__ = (
        Index("ix_properties_price", "price"),
        Index("ix_properties_price_per_sqft", "price_per_sqft"),
        Index("ix_properties_locality_zone", "locality_id", "zone"),
        Index("ix_properties_location", "latitude", "longitude"),
        Index("ix_properties_listing_date", "listing_date"),
    )


class PriceHistory(Base):
    """Tracks price changes over time for trend analysis."""
    __tablename__ = "price_history"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    property_id = Column(String(36), ForeignKey("properties.id"), nullable=False)
    price = Column(Float, nullable=False)
    price_per_sqft = Column(Float, nullable=True)
    source = Column(SAEnum(Platform), nullable=False)
    recorded_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    property = relationship("Property", back_populates="price_history")

    __table_args__ = (
        Index("ix_price_history_property_date", "property_id", "recorded_at"),
    )
