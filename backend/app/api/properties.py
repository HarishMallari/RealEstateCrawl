"""
Property API endpoints — search, filter, compare across platforms.
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc, asc
from sqlalchemy.orm import joinedload

from app.database import get_async_session
from app.models.property import Property, PriceHistory, Platform, BangaloreZone, PropertyType
from app.models.locality import Locality
from app.api.schemas import (
    PropertyResponse, PropertyListResponse, CrossPlatformComparison
)

router = APIRouter(prefix="/properties")


@router.get("", response_model=PropertyListResponse)
async def list_properties(
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    zone: Optional[str] = None,
    locality: Optional[str] = None,
    bhk_type: Optional[str] = None,
    property_type: Optional[str] = None,
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    min_area: Optional[float] = None,
    max_area: Optional[float] = None,
    min_price_per_sqft: Optional[float] = None,
    max_price_per_sqft: Optional[float] = None,
    possession_status: Optional[str] = None,
    builder_name: Optional[str] = None,
    rera_registered: Optional[bool] = None,
    source: Optional[str] = None,
    listing_type: Optional[str] = "sale",
    sort_by: str = "listing_date",
    sort_order: str = "desc",
    session: AsyncSession = Depends(get_async_session),
):
    """
    List and filter properties with extensive filtering options.
    Supports pagination, sorting, and filtering by all major attributes.
    """
    query = select(Property).where(Property.is_active == True)

    # Apply filters
    if zone:
        try:
            query = query.where(Property.zone == BangaloreZone(zone.lower()))
        except ValueError:
            pass

    if locality:
        query = query.join(Property.locality).where(
            Locality.canonical_name.ilike(f"%{locality}%")
        )

    if bhk_type:
        query = query.where(Property.bhk_type == bhk_type.upper())

    if property_type:
        try:
            query = query.where(Property.property_type == PropertyType(property_type.lower()))
        except ValueError:
            pass

    if min_price is not None:
        query = query.where(Property.price >= min_price)
    if max_price is not None:
        query = query.where(Property.price <= max_price)

    if min_area is not None:
        query = query.where(
            or_(
                Property.super_buildup_area_sqft >= min_area,
                Property.carpet_area_sqft >= min_area,
                Property.plot_size_sqft >= min_area,
            )
        )
    if max_area is not None:
        query = query.where(
            or_(
                Property.super_buildup_area_sqft <= max_area,
                Property.carpet_area_sqft <= max_area,
                Property.plot_size_sqft <= max_area,
            )
        )

    if min_price_per_sqft is not None:
        query = query.where(Property.price_per_sqft >= min_price_per_sqft)
    if max_price_per_sqft is not None:
        query = query.where(Property.price_per_sqft <= max_price_per_sqft)

    if possession_status:
        query = query.where(Property.possession_status == possession_status)

    if builder_name:
        query = query.where(Property.builder_name.ilike(f"%{builder_name}%"))

    if rera_registered is not None:
        query = query.where(Property.rera_registered == rera_registered)

    if source:
        try:
            query = query.where(Property.primary_source == Platform(source))
        except ValueError:
            pass

    if listing_type:
        query = query.where(Property.listing_type == listing_type)

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await session.execute(count_query)
    total = total_result.scalar() or 0

    # Sort
    sort_column = getattr(Property, sort_by, Property.listing_date)
    if sort_order == "asc":
        query = query.order_by(asc(sort_column))
    else:
        query = query.order_by(desc(sort_column))

    # Paginate
    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.options(joinedload(Property.locality))

    result = await session.execute(query)
    properties = result.unique().scalars().all()

    return PropertyListResponse(
        total=total,
        page=page,
        page_size=page_size,
        properties=[_property_to_response(p) for p in properties],
    )


@router.get("/{property_id}", response_model=PropertyResponse)
async def get_property(
    property_id: str,
    session: AsyncSession = Depends(get_async_session),
):
    """Get detailed property information by ID."""
    result = await session.execute(
        select(Property)
        .where(Property.id == property_id)
        .options(joinedload(Property.locality))
    )
    prop = result.unique().scalar_one_or_none()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")
    return _property_to_response(prop)


@router.get("/{property_id}/price-history")
async def get_price_history(
    property_id: str,
    session: AsyncSession = Depends(get_async_session),
):
    """Get historical price records for a property."""
    result = await session.execute(
        select(PriceHistory)
        .where(PriceHistory.property_id == property_id)
        .order_by(PriceHistory.recorded_at)
    )
    history = result.scalars().all()
    return {
        "property_id": str(property_id),
        "history": [
            {
                "price": h.price,
                "price_per_sqft": h.price_per_sqft,
                "source": h.source.value if h.source else None,
                "recorded_at": h.recorded_at.isoformat(),
            }
            for h in history
        ],
    }


@router.get("/{property_id}/cross-platform")
async def cross_platform_comparison(
    property_id: str,
    session: AsyncSession = Depends(get_async_session),
):
    """
    Compare the same property across all platforms it appears on.
    Uses deduplication fingerprint to find matching listings.
    """
    result = await session.execute(
        select(Property).where(Property.id == property_id)
    )
    prop = result.scalar_one_or_none()
    if not prop:
        raise HTTPException(status_code=404, detail="Property not found")

    # Find similar properties (same fingerprint or close match)
    similar_query = select(Property).where(
        and_(
            Property.id != property_id,
            Property.fingerprint == prop.fingerprint,
            Property.is_active == True,
        )
    )
    similar_result = await session.execute(similar_query)
    similar = similar_result.scalars().all()

    platforms = {
        prop.primary_source.value: {
            "price": prop.price,
            "price_per_sqft": prop.price_per_sqft,
            "url": prop.source_url,
            "last_seen": prop.last_seen_date.isoformat() if prop.last_seen_date else None,
        }
    }

    for s in similar:
        platforms[s.primary_source.value] = {
            "price": s.price,
            "price_per_sqft": s.price_per_sqft,
            "url": s.source_url,
            "last_seen": s.last_seen_date.isoformat() if s.last_seen_date else None,
        }

    locality_name = prop.locality.canonical_name if prop.locality else None

    return CrossPlatformComparison(
        property_id=property_id,
        locality=locality_name or "Unknown",
        bhk_type=prop.bhk_type,
        platforms=platforms,
    )


def _property_to_response(prop: Property) -> PropertyResponse:
    """Convert ORM Property to API response."""
    return PropertyResponse(
        id=prop.id,
        price=prop.price,
        price_per_sqft=prop.price_per_sqft,
        listing_type=prop.listing_type.value if prop.listing_type else None,
        plot_size_sqft=prop.plot_size_sqft,
        carpet_area_sqft=prop.carpet_area_sqft,
        super_buildup_area_sqft=prop.super_buildup_area_sqft,
        bhk_type=prop.bhk_type,
        property_type=prop.property_type.value if prop.property_type else None,
        furnishing=prop.furnishing.value if prop.furnishing else None,
        possession_status=prop.possession_status.value if prop.possession_status else None,
        facing=prop.facing,
        floor_number=prop.floor_number,
        total_floors=prop.total_floors,
        builder_name=prop.builder_name,
        project_name=prop.project_name,
        rera_id=prop.rera_id,
        rera_registered=prop.rera_registered,
        amenities=prop.amenities or [],
        address=prop.address,
        latitude=prop.latitude,
        longitude=prop.longitude,
        locality_name=prop.locality.canonical_name if prop.locality else None,
        zone=prop.zone.value if prop.zone else None,
        primary_source=prop.primary_source.value if prop.primary_source else "unknown",
        source_url=prop.source_url,
        listing_date=prop.listing_date,
        last_seen_date=prop.last_seen_date,
        is_active=prop.is_active,
        created_at=prop.created_at,
        updated_at=prop.updated_at,
    )
