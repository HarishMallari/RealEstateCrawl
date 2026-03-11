"""
Social Feeds API endpoints.

Provides endpoints for:
  - Listing / filtering / searching social-sourced property listings
  - Uploading WhatsApp / Telegram chat exports
  - Managing monitored channels
  - Social feed stats and analytics
"""
import uuid
from typing import Optional, List
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Query, HTTPException, UploadFile, File, Form
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc, asc, case, Integer

from app.database import get_async_session
from app.models.social import SocialListing, SocialChannelConfig, SocialSource, DataConfidence

router = APIRouter(prefix="/social")


# ── GET /social/listings — Paginated, filtered social listings ──

@router.get("/listings")
async def list_social_listings(
    session: AsyncSession = Depends(get_async_session),
    page: int = Query(1, ge=1),
    page_size: int = Query(20, ge=1, le=100),
    platform: Optional[str] = Query(None, description="Filter by platform: telegram, whatsapp, facebook_group, etc."),
    confidence: Optional[str] = Query(None, description="Filter by confidence: high, medium, low"),
    locality: Optional[str] = Query(None),
    bhk: Optional[str] = Query(None),
    property_type: Optional[str] = Query(None),
    listed_by: Optional[str] = Query(None, description="owner, broker, builder"),
    min_price: Optional[float] = Query(None),
    max_price: Optional[float] = Query(None),
    min_area: Optional[float] = Query(None),
    max_area: Optional[float] = Query(None),
    search: Optional[str] = Query(None, description="Full-text search in raw_text"),
    sort_by: Optional[str] = Query("posted_at", description="Sort field: posted_at, price, area_sqft, confidence, created_at"),
    sort_order: Optional[str] = Query("desc", description="asc or desc"),
):
    """Return paginated social listings with filters."""
    query = select(SocialListing).where(SocialListing.is_spam == False)

    # Platform filter
    if platform:
        try:
            plat_enum = SocialSource(platform.lower())
            query = query.where(SocialListing.source_platform == plat_enum)
        except ValueError:
            pass

    # Confidence filter
    if confidence:
        try:
            conf_enum = DataConfidence(confidence.lower())
            query = query.where(SocialListing.confidence == conf_enum)
        except ValueError:
            pass

    # Other filters
    if locality:
        query = query.where(SocialListing.locality.ilike(f"%{locality}%"))
    if bhk:
        query = query.where(SocialListing.bhk_type == bhk)
    if property_type:
        query = query.where(SocialListing.property_type.ilike(f"%{property_type}%"))
    if listed_by:
        query = query.where(SocialListing.listed_by == listed_by.lower())
    if min_price is not None:
        query = query.where(SocialListing.price >= min_price)
    if max_price is not None:
        query = query.where(SocialListing.price <= max_price)
    if min_area is not None:
        query = query.where(SocialListing.area_sqft >= min_area)
    if max_area is not None:
        query = query.where(SocialListing.area_sqft <= max_area)
    if search:
        query = query.where(SocialListing.raw_text.ilike(f"%{search}%"))

    # Count
    count_q = select(func.count()).select_from(query.subquery())
    total_result = await session.execute(count_q)
    total = total_result.scalar() or 0

    # Sort
    sort_map = {
        "posted_at": SocialListing.posted_at,
        "price": SocialListing.price,
        "area_sqft": SocialListing.area_sqft,
        "confidence": SocialListing.confidence,
        "created_at": SocialListing.created_at,
    }
    sort_col = sort_map.get(sort_by, SocialListing.posted_at)
    query = query.order_by(desc(sort_col) if sort_order == "desc" else asc(sort_col))

    # Paginate
    offset = (page - 1) * page_size
    query = query.offset(offset).limit(page_size)

    result = await session.execute(query)
    listings = result.scalars().all()

    return {
        "total": total,
        "page": page,
        "page_size": page_size,
        "total_pages": (total + page_size - 1) // page_size,
        "listings": [
            {
                "id": l.id,
                "source_platform": l.source_platform.value if l.source_platform else None,
                "source_group": l.source_group,
                "source_url": l.source_url,
                "posted_by": l.posted_by,
                "posted_at": l.posted_at.isoformat() if l.posted_at else None,
                "price": l.price,
                "price_per_sqft": l.price_per_sqft,
                "area_sqft": l.area_sqft,
                "bhk_type": l.bhk_type,
                "property_type": l.property_type,
                "possession_status": l.possession_status,
                "locality": l.locality,
                "zone": l.zone,
                "listed_by": l.listed_by,
                "contact_name": l.contact_name,
                "contact_phone": l.contact_phone,
                "raw_text": l.raw_text[:500] if l.raw_text else None,
                "confidence": l.confidence.value if l.confidence else "low",
                "is_duplicate": l.is_duplicate,
                "created_at": l.created_at.isoformat() if l.created_at else None,
            }
            for l in listings
        ],
    }


# ── GET /social/listings/{id} — Single listing detail ──

@router.get("/listings/{listing_id}")
async def get_social_listing(
    listing_id: str,
    session: AsyncSession = Depends(get_async_session),
):
    result = await session.execute(
        select(SocialListing).where(SocialListing.id == listing_id)
    )
    listing = result.scalar_one_or_none()

    if not listing:
        raise HTTPException(status_code=404, detail="Social listing not found")

    return {
        "id": listing.id,
        "source_platform": listing.source_platform.value if listing.source_platform else None,
        "source_group": listing.source_group,
        "source_url": listing.source_url,
        "source_message_id": listing.source_message_id,
        "posted_by": listing.posted_by,
        "posted_at": listing.posted_at.isoformat() if listing.posted_at else None,
        "price": listing.price,
        "price_per_sqft": listing.price_per_sqft,
        "area_sqft": listing.area_sqft,
        "bhk_type": listing.bhk_type,
        "property_type": listing.property_type,
        "possession_status": listing.possession_status,
        "locality": listing.locality,
        "all_localities": listing.all_localities or [],
        "zone": listing.zone,
        "listed_by": listing.listed_by,
        "contact_name": listing.contact_name,
        "contact_phone": listing.contact_phone,
        "raw_text": listing.raw_text,
        "extracted_data": listing.extracted_data or {},
        "images": listing.images or [],
        "confidence": listing.confidence.value if listing.confidence else "low",
        "is_spam": listing.is_spam,
        "is_duplicate": listing.is_duplicate,
        "duplicate_of_id": listing.duplicate_of_id,
        "fingerprint": listing.fingerprint,
        "linked_property_id": listing.linked_property_id,
        "created_at": listing.created_at.isoformat() if listing.created_at else None,
        "updated_at": listing.updated_at.isoformat() if listing.updated_at else None,
    }


# ── POST /social/upload-chat — Upload WhatsApp / Telegram chat export ──

@router.post("/upload-chat")
async def upload_chat_export(
    file: UploadFile = File(...),
    group_name: str = Form("Chat Export"),
    platform: str = Form("whatsapp"),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Upload a WhatsApp or Telegram chat export (.txt file).
    Parses the file, extracts property listings, and stores them.
    """
    if not file.filename.endswith(".txt"):
        raise HTTPException(status_code=400, detail="Only .txt chat export files are supported")

    content = await file.read()
    try:
        text = content.decode("utf-8")
    except UnicodeDecodeError:
        try:
            text = content.decode("utf-8-sig")
        except Exception:
            raise HTTPException(status_code=400, detail="Could not decode file. Ensure UTF-8 encoding.")

    if platform.lower() == "whatsapp":
        from app.scrapers.whatsapp_crawler import process_whatsapp_export
        stats = await process_whatsapp_export(text, group_name)
    else:
        # Generic: treat each line as a potential message
        from app.pipeline.social_extractor import extract_property_from_text, social_listing_fingerprint
        from app.models.social import SocialListing as SL, DataConfidence as DC
        from sqlalchemy import select as sel

        lines = text.strip().split("\n")
        stats = {"total_messages_parsed": len(lines), "property_messages_found": 0, "saved": 0, "duplicates_skipped": 0, "by_confidence": {"high": 0, "medium": 0, "low": 0}}

        for line in lines:
            line = line.strip()
            if len(line) < 20:
                continue

            extracted = extract_property_from_text(
                text=line,
                source=platform.lower(),
                source_group=group_name,
            )
            if not extracted:
                continue

            stats["property_messages_found"] += 1

            fp = social_listing_fingerprint(
                extracted.get("locality"),
                extracted.get("bhk_type"),
                extracted.get("area_sqft"),
                extracted.get("price"),
                extracted.get("contact_phone"),
            )

            existing = await session.execute(sel(SL).where(SL.fingerprint == fp))
            if existing.scalar_one_or_none():
                stats["duplicates_skipped"] += 1
                continue

            source_map = {
                "telegram": SocialSource.TELEGRAM,
                "whatsapp": SocialSource.WHATSAPP,
                "chat_export": SocialSource.CHAT_EXPORT,
            }

            listing = SL(
                id=str(uuid.uuid4()),
                source_platform=source_map.get(platform.lower(), SocialSource.CHAT_EXPORT),
                source_group=group_name,
                posted_by=extracted.get("posted_by", ""),
                price=extracted.get("price"),
                area_sqft=extracted.get("area_sqft"),
                bhk_type=extracted.get("bhk_type"),
                property_type=extracted.get("property_type"),
                possession_status=extracted.get("possession_status"),
                locality=extracted.get("locality"),
                listed_by=extracted.get("listed_by", "unknown"),
                contact_phone=extracted.get("contact_phone"),
                raw_text=line[:2000],
                extracted_data=extracted,
                confidence=DC(extracted.get("confidence", "low")),
                fingerprint=fp,
            )

            if listing.price and listing.area_sqft:
                listing.price_per_sqft = round(listing.price / listing.area_sqft, 2)

            session.add(listing)
            stats["saved"] += 1
            stats["by_confidence"][extracted.get("confidence", "low")] += 1

        await session.commit()

    return {
        "message": "Chat export processed successfully",
        "filename": file.filename,
        "platform": platform,
        "group_name": group_name,
        "stats": stats,
    }


# ── GET /social/stats — Social feed overview statistics ──

@router.get("/stats")
async def social_stats(
    session: AsyncSession = Depends(get_async_session),
):
    """Return overview statistics for social-sourced listings."""

    # Total listings
    total_q = await session.execute(
        select(func.count(SocialListing.id)).where(SocialListing.is_spam == False)
    )
    total = total_q.scalar() or 0

    # By platform
    plat_q = await session.execute(
        select(
            SocialListing.source_platform,
            func.count(SocialListing.id).label("count"),
        )
        .where(SocialListing.is_spam == False)
        .group_by(SocialListing.source_platform)
    )
    by_platform = {
        row.source_platform.value if row.source_platform else "other": row.count
        for row in plat_q.all()
    }

    # By confidence
    conf_q = await session.execute(
        select(
            SocialListing.confidence,
            func.count(SocialListing.id).label("count"),
        )
        .where(SocialListing.is_spam == False)
        .group_by(SocialListing.confidence)
    )
    by_confidence = {
        row.confidence.value if row.confidence else "low": row.count
        for row in conf_q.all()
    }

    # By locality (top 10)
    loc_q = await session.execute(
        select(
            SocialListing.locality,
            func.count(SocialListing.id).label("count"),
        )
        .where(and_(SocialListing.is_spam == False, SocialListing.locality.isnot(None)))
        .group_by(SocialListing.locality)
        .order_by(desc("count"))
        .limit(10)
    )
    top_localities = [
        {"locality": row.locality, "count": row.count}
        for row in loc_q.all()
    ]

    # Recent 24h / 7d counts
    now = datetime.utcnow()
    day_ago = now - timedelta(days=1)
    week_ago = now - timedelta(days=7)

    recent_24h = await session.execute(
        select(func.count(SocialListing.id)).where(
            and_(SocialListing.created_at >= day_ago, SocialListing.is_spam == False)
        )
    )
    recent_7d = await session.execute(
        select(func.count(SocialListing.id)).where(
            and_(SocialListing.created_at >= week_ago, SocialListing.is_spam == False)
        )
    )

    # Average price by platform
    avg_price_q = await session.execute(
        select(
            SocialListing.source_platform,
            func.avg(SocialListing.price).label("avg_price"),
            func.avg(SocialListing.price_per_sqft).label("avg_ppsf"),
        )
        .where(and_(SocialListing.is_spam == False, SocialListing.price.isnot(None)))
        .group_by(SocialListing.source_platform)
    )
    avg_prices = {
        row.source_platform.value if row.source_platform else "other": {
            "avg_price": round(row.avg_price, 0) if row.avg_price else None,
            "avg_price_per_sqft": round(row.avg_ppsf, 0) if row.avg_ppsf else None,
        }
        for row in avg_price_q.all()
    }

    # Spam count
    spam_q = await session.execute(
        select(func.count(SocialListing.id)).where(SocialListing.is_spam == True)
    )
    spam_count = spam_q.scalar() or 0

    # Duplicate count
    dup_q = await session.execute(
        select(func.count(SocialListing.id)).where(SocialListing.is_duplicate == True)
    )
    dup_count = dup_q.scalar() or 0

    return {
        "total_listings": total,
        "last_24h": recent_24h.scalar() or 0,
        "last_7d": recent_7d.scalar() or 0,
        "spam_filtered": spam_count,
        "duplicates_found": dup_count,
        "by_platform": by_platform,
        "by_confidence": by_confidence,
        "top_localities": top_localities,
        "avg_prices_by_platform": avg_prices,
    }


# ── GET /social/channels — Monitored channels ──

@router.get("/channels")
async def list_channels(
    session: AsyncSession = Depends(get_async_session),
    platform: Optional[str] = Query(None),
    active_only: bool = Query(True),
):
    """List all monitored social channels."""
    query = select(SocialChannelConfig)

    if platform:
        try:
            query = query.where(SocialChannelConfig.platform == SocialSource(platform.lower()))
        except ValueError:
            pass

    if active_only:
        query = query.where(SocialChannelConfig.is_active == True)

    query = query.order_by(SocialChannelConfig.platform, SocialChannelConfig.channel_name)
    result = await session.execute(query)
    channels = result.scalars().all()

    return {
        "total": len(channels),
        "channels": [
            {
                "id": ch.id,
                "platform": ch.platform.value if ch.platform else None,
                "channel_name": ch.channel_name,
                "channel_id": ch.channel_id,
                "channel_url": ch.channel_url,
                "is_active": ch.is_active,
                "last_checked_at": ch.last_checked_at.isoformat() if ch.last_checked_at else None,
                "last_message_id": ch.last_message_id,
                "total_messages_processed": ch.total_messages_processed,
                "total_listings_extracted": ch.total_listings_extracted,
                "created_at": ch.created_at.isoformat() if ch.created_at else None,
            }
            for ch in channels
        ],
    }


# ── POST /social/channels — Add a new channel to monitor ──

@router.post("/channels")
async def add_channel(
    data: dict,
    session: AsyncSession = Depends(get_async_session),
):
    """Add a new social channel to monitor."""
    try:
        platform = SocialSource(data.get("platform", "").lower())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid platform. Valid: {[s.value for s in SocialSource]}")

    channel = SocialChannelConfig(
        id=str(uuid.uuid4()),
        platform=platform,
        channel_name=data.get("channel_name", ""),
        channel_id=data.get("channel_id"),
        channel_url=data.get("channel_url"),
        is_active=data.get("is_active", True),
        config_data=data.get("config_data", {}),
    )

    session.add(channel)
    await session.commit()

    return {
        "message": "Channel added successfully",
        "channel": {
            "id": channel.id,
            "platform": channel.platform.value,
            "channel_name": channel.channel_name,
            "is_active": channel.is_active,
        },
    }


# ── PATCH /social/channels/{id} — Update channel config ──

@router.patch("/channels/{channel_id}")
async def update_channel(
    channel_id: str,
    data: dict,
    session: AsyncSession = Depends(get_async_session),
):
    result = await session.execute(
        select(SocialChannelConfig).where(SocialChannelConfig.id == channel_id)
    )
    channel = result.scalar_one_or_none()
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")

    if "is_active" in data:
        channel.is_active = data["is_active"]
    if "channel_name" in data:
        channel.channel_name = data["channel_name"]
    if "channel_url" in data:
        channel.channel_url = data["channel_url"]
    if "config_data" in data:
        channel.config_data = data["config_data"]

    channel.updated_at = datetime.utcnow()
    await session.commit()

    return {"message": "Channel updated", "id": channel_id}


# ── DELETE /social/channels/{id} — Remove a monitored channel ──

@router.delete("/channels/{channel_id}")
async def delete_channel(
    channel_id: str,
    session: AsyncSession = Depends(get_async_session),
):
    result = await session.execute(
        select(SocialChannelConfig).where(SocialChannelConfig.id == channel_id)
    )
    channel = result.scalar_one_or_none()
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")

    await session.delete(channel)
    await session.commit()

    return {"message": "Channel deleted", "id": channel_id}


# ── GET /social/platforms — Available platforms metadata ──

@router.get("/platforms")
async def list_platforms():
    """Return list of supported social platforms with metadata."""
    platform_info = {
        "telegram": {"label": "Telegram", "icon": "telegram", "color": "#0088cc", "auto_supported": True},
        "whatsapp": {"label": "WhatsApp", "icon": "whatsapp", "color": "#25d366", "auto_supported": False, "note": "Manual chat export supported"},
        "facebook_group": {"label": "Facebook Groups", "icon": "facebook", "color": "#1877f2", "auto_supported": True},
        "facebook_marketplace": {"label": "FB Marketplace", "icon": "facebook", "color": "#1877f2", "auto_supported": True},
        "instagram": {"label": "Instagram", "icon": "instagram", "color": "#e4405f", "auto_supported": True},
        "twitter": {"label": "Twitter / X", "icon": "twitter", "color": "#1da1f2", "auto_supported": True, "note": "Requires API key"},
        "reddit": {"label": "Reddit", "icon": "reddit", "color": "#ff4500", "auto_supported": True},
        "youtube": {"label": "YouTube", "icon": "youtube", "color": "#ff0000", "auto_supported": True, "note": "Requires API key"},
        "olx": {"label": "OLX", "icon": "olx", "color": "#002f34", "auto_supported": True},
        "quikr_classifieds": {"label": "Quikr", "icon": "quikr", "color": "#00a4e4", "auto_supported": True},
        "chat_export": {"label": "Chat Export", "icon": "upload", "color": "#6b7280", "auto_supported": False, "note": "Upload .txt file"},
    }

    return {"platforms": platform_info}
