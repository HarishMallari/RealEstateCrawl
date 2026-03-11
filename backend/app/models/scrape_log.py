import uuid
from datetime import datetime
from sqlalchemy import Column, String, Float, Integer, DateTime, Text, Boolean, Index, JSON
from app.database import Base
from app.models.property import Platform
from sqlalchemy import Enum as SAEnum


class ScrapeLog(Base):
    """Tracks scraping runs for monitoring and data freshness."""
    __tablename__ = "scrape_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    platform = Column(SAEnum(Platform), nullable=False, index=True)
    started_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)
    status = Column(String(20), nullable=False, default="running")  # running, completed, failed
    total_listings_found = Column(Integer, default=0)
    new_listings = Column(Integer, default=0)
    updated_listings = Column(Integer, default=0)
    errors_count = Column(Integer, default=0)
    error_details = Column(JSON, default=list)
    duration_seconds = Column(Float, nullable=True)

    __table_args__ = (
        Index("ix_scrape_logs_platform_status", "platform", "status"),
        Index("ix_scrape_logs_started", "started_at"),
    )
