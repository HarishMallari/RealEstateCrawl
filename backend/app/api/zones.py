"""
Zone-to-Locality Drill-Down API endpoints.
Provides zone summaries, locality drill-downs, filtered property listings,
and broker/owner leaderboards.
"""
from typing import Optional, List
from datetime import datetime, timedelta
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, and_, or_, desc, asc, case, Integer, Float
from sqlalchemy.orm import joinedload

from app.database import get_async_session
from app.models.property import (
    Property, PriceHistory, Platform, BangaloreZone,
    PropertyType, FurnishingStatus, PossessionStatus, ListedBy,
)
from app.models.locality import Locality, LocalityStat

router = APIRouter(prefix="/zones")

# ── Zone ↔ Corridor mapping ────────────────────────────────
ZONE_CORRIDORS = {
    "north": ["Hebbal", "Yelahanka", "Devanahalli", "Thanisandra", "Jakkur", "Bellary Road", "Manyata Tech Park"],
    "south": ["Jayanagar", "JP Nagar", "Banashankari", "BTM Layout", "HSR Layout", "Electronic City", "Kanakapura Road"],
    "east":  ["Whitefield", "KR Puram", "Marathahalli", "Varthur", "Sarjapur Road", "ITPL", "Brookefield", "Hoskote"],
    "west":  ["Rajajinagar", "Malleshwaram", "Yeshwanthpur", "Nagarbhavi", "Kengeri", "Mysore Road", "Tumkur Road"],
}


@router.get("")
async def list_zones(
    session: AsyncSession = Depends(get_async_session),
):
    """
    Return all 4 zones with summary stats:
    total listings, avg price/sqft, price range, new listings in 7 days.
    """
    now = datetime.utcnow()
    seven_days_ago = now - timedelta(days=7)

    zones = ["north", "south", "east", "west"]
    results = []

    for zone_name in zones:
        try:
            zone_enum = BangaloreZone(zone_name)
        except ValueError:
            continue

        # Main stats
        stats_q = select(
            func.count(Property.id).label("total"),
            func.avg(Property.price_per_sqft).label("avg_ppsf"),
            func.min(Property.price_per_sqft).label("min_ppsf"),
            func.max(Property.price_per_sqft).label("max_ppsf"),
            func.min(Property.price).label("min_price"),
            func.max(Property.price).label("max_price"),
        ).where(
            and_(Property.zone == zone_enum, Property.is_active == True)
        )
        res = await session.execute(stats_q)
        row = res.one()

        # New listings in last 7 days
        new_q = select(func.count(Property.id)).where(
            and_(
                Property.zone == zone_enum,
                Property.is_active == True,
                Property.listing_date >= seven_days_ago,
            )
        )
        new_res = await session.execute(new_q)
        new_count = new_res.scalar() or 0

        results.append({
            "zone": zone_name,
            "zone_label": zone_name.capitalize() + " Bangalore",
            "corridors": ZONE_CORRIDORS.get(zone_name, []),
            "total_listings": row.total or 0,
            "avg_price_per_sqft": round(row.avg_ppsf, 2) if row.avg_ppsf else 0,
            "min_price_per_sqft": round(row.min_ppsf, 2) if row.min_ppsf else 0,
            "max_price_per_sqft": round(row.max_ppsf, 2) if row.max_ppsf else 0,
            "min_price": round(row.min_price, 0) if row.min_price else 0,
            "max_price": round(row.max_price, 0) if row.max_price else 0,
            "new_listings_7d": new_count,
        })

    return {"zones": results}


@router.get("/{zone}/localities")
async def zone_localities(
    zone: str,
    session: AsyncSession = Depends(get_async_session),
):
    """
    Return all localities within a zone with stats and price trend indicator.
    """
    try:
        zone_enum = BangaloreZone(zone.lower())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid zone: {zone}")

    now = datetime.utcnow()
    thirty_days_ago = now - timedelta(days=30)

    # Get all localities in zone
    loc_q = select(Locality).where(Locality.zone == zone_enum).order_by(Locality.canonical_name)
    loc_res = await session.execute(loc_q)
    localities = loc_res.scalars().all()

    results = []
    for loc in localities:
        # Active listing count & avg price
        stats_q = select(
            func.count(Property.id).label("total"),
            func.avg(Property.price_per_sqft).label("avg_ppsf"),
            func.min(Property.price_per_sqft).label("min_ppsf"),
            func.max(Property.price_per_sqft).label("max_ppsf"),
        ).where(
            and_(Property.locality_id == loc.id, Property.is_active == True)
        )
        stats_res = await session.execute(stats_q)
        stats_row = stats_res.one()

        # Price trend from locality_stats
        stat_q = (
            select(LocalityStat)
            .where(LocalityStat.locality_id == loc.id)
            .order_by(desc(LocalityStat.computed_at))
            .limit(1)
        )
        stat_res = await session.execute(stat_q)
        stat = stat_res.scalar_one_or_none()

        # Determine trend indicator
        trend = "stable"
        trend_pct = 0.0
        if stat and stat.price_change_1m_pct is not None:
            trend_pct = stat.price_change_1m_pct
            if trend_pct > 1.5:
                trend = "rising"
            elif trend_pct < -1.5:
                trend = "falling"

        results.append({
            "locality_id": loc.id,
            "locality_name": loc.canonical_name,
            "total_listings": stats_row.total or 0,
            "avg_price_per_sqft": round(stats_row.avg_ppsf, 2) if stats_row.avg_ppsf else 0,
            "min_price_per_sqft": round(stats_row.min_ppsf, 2) if stats_row.min_ppsf else 0,
            "max_price_per_sqft": round(stats_row.max_ppsf, 2) if stats_row.max_ppsf else 0,
            "trend": trend,
            "trend_pct": round(trend_pct, 1),
            "infrastructure_score": loc.infrastructure_score,
            "nearest_metro": loc.nearest_metro_station,
        })

    return {
        "zone": zone.lower(),
        "zone_label": zone.capitalize() + " Bangalore",
        "localities": results,
    }


@router.get("/{zone}/localities/{locality_name}/properties")
async def zone_locality_properties(
    zone: str,
    locality_name: str,
    # Pagination
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    # Sorting
    sort_by: str = Query("listing_date", regex="^(listing_date|price|price_per_sqft|super_buildup_area_sqft|carpet_area_sqft)$"),
    sort_order: str = Query("desc", regex="^(asc|desc)$"),
    # Filters
    min_price: Optional[float] = None,
    max_price: Optional[float] = None,
    listed_by: Optional[str] = None,  # owner, broker, builder
    bhk_type: Optional[str] = None,   # comma-separated: "2 BHK,3 BHK"
    property_type: Optional[str] = None,  # comma-separated
    min_area: Optional[float] = None,
    max_area: Optional[float] = None,
    possession_status: Optional[str] = None,  # comma-separated
    furnishing: Optional[str] = None,  # comma-separated
    listing_age: Optional[int] = None,  # days: 7, 30, 90
    source: Optional[str] = None,  # comma-separated platform names
    rera_registered: Optional[bool] = None,
    session: AsyncSession = Depends(get_async_session),
):
    """
    Filtered, sorted, paginated property listings for a specific locality.
    """
    try:
        zone_enum = BangaloreZone(zone.lower())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid zone: {zone}")

    # Find locality
    loc_q = select(Locality).where(
        and_(
            Locality.zone == zone_enum,
            Locality.canonical_name.ilike(locality_name.replace("-", " ")),
        )
    )
    loc_res = await session.execute(loc_q)
    loc = loc_res.scalar_one_or_none()
    if not loc:
        raise HTTPException(status_code=404, detail=f"Locality '{locality_name}' not found in {zone}")

    # Base query
    query = select(Property).where(
        and_(Property.locality_id == loc.id, Property.is_active == True)
    )

    # Apply filters
    if min_price is not None:
        query = query.where(Property.price >= min_price)
    if max_price is not None:
        query = query.where(Property.price <= max_price)

    if listed_by:
        try:
            query = query.where(Property.listed_by == ListedBy(listed_by.lower()))
        except ValueError:
            pass

    if bhk_type:
        bhk_list = [b.strip() for b in bhk_type.split(",")]
        query = query.where(Property.bhk_type.in_(bhk_list))

    if property_type:
        pt_list = [p.strip().lower() for p in property_type.split(",")]
        valid_pts = []
        for pt in pt_list:
            try:
                valid_pts.append(PropertyType(pt))
            except ValueError:
                pass
        if valid_pts:
            query = query.where(Property.property_type.in_(valid_pts))

    if min_area is not None:
        query = query.where(
            or_(
                Property.super_buildup_area_sqft >= min_area,
                Property.carpet_area_sqft >= min_area,
            )
        )
    if max_area is not None:
        query = query.where(
            or_(
                Property.super_buildup_area_sqft <= max_area,
                Property.carpet_area_sqft <= max_area,
            )
        )

    if possession_status:
        ps_list = [p.strip().lower() for p in possession_status.split(",")]
        valid_ps = []
        for ps in ps_list:
            try:
                valid_ps.append(PossessionStatus(ps))
            except ValueError:
                pass
        if valid_ps:
            query = query.where(Property.possession_status.in_(valid_ps))

    if furnishing:
        f_list = [f_.strip().lower() for f_ in furnishing.split(",")]
        valid_f = []
        for fv in f_list:
            try:
                valid_f.append(FurnishingStatus(fv))
            except ValueError:
                pass
        if valid_f:
            query = query.where(Property.furnishing.in_(valid_f))

    if listing_age is not None:
        cutoff = datetime.utcnow() - timedelta(days=listing_age)
        query = query.where(Property.listing_date >= cutoff)

    if source:
        src_list = [s.strip() for s in source.split(",")]
        valid_src = []
        for sv in src_list:
            try:
                valid_src.append(Platform(sv))
            except ValueError:
                pass
        if valid_src:
            query = query.where(Property.primary_source.in_(valid_src))

    if rera_registered is not None:
        query = query.where(Property.rera_registered == rera_registered)

    # Count
    count_q = select(func.count()).select_from(query.subquery())
    total_res = await session.execute(count_q)
    total = total_res.scalar() or 0

    # Sort
    sort_col = getattr(Property, sort_by, Property.listing_date)
    query = query.order_by(asc(sort_col) if sort_order == "asc" else desc(sort_col))

    # Paginate
    query = query.offset((page - 1) * page_size).limit(page_size)
    query = query.options(joinedload(Property.locality))

    result = await session.execute(query)
    properties = result.unique().scalars().all()

    return {
        "zone": zone.lower(),
        "locality_name": loc.canonical_name,
        "total": total,
        "page": page,
        "page_size": page_size,
        "properties": [_prop_to_dict(p) for p in properties],
    }


@router.get("/{zone}/localities/{locality_name}/leaderboard")
async def zone_locality_leaderboard(
    zone: str,
    locality_name: str,
    session: AsyncSession = Depends(get_async_session),
):
    """
    Top brokers and owners in a locality ranked by listing count and freshness.
    """
    try:
        zone_enum = BangaloreZone(zone.lower())
    except ValueError:
        raise HTTPException(status_code=400, detail=f"Invalid zone: {zone}")

    loc_q = select(Locality).where(
        and_(
            Locality.zone == zone_enum,
            Locality.canonical_name.ilike(locality_name.replace("-", " ")),
        )
    )
    loc_res = await session.execute(loc_q)
    loc = loc_res.scalar_one_or_none()
    if not loc:
        raise HTTPException(status_code=404, detail=f"Locality '{locality_name}' not found in {zone}")

    # Top brokers
    broker_q = (
        select(
            Property.broker_name,
            Property.agency_name,
            func.count(Property.id).label("listing_count"),
            func.min(Property.price).label("min_price"),
            func.max(Property.price).label("max_price"),
            func.avg(Property.price).label("avg_price"),
            func.max(Property.listing_date).label("latest_listing"),
        )
        .where(
            and_(
                Property.locality_id == loc.id,
                Property.is_active == True,
                Property.listed_by == ListedBy.BROKER,
                Property.broker_name.isnot(None),
            )
        )
        .group_by(Property.broker_name, Property.agency_name)
        .order_by(desc("listing_count"), desc("latest_listing"))
        .limit(5)
    )
    broker_res = await session.execute(broker_q)
    brokers = broker_res.all()

    # Top owners
    owner_q = (
        select(
            Property.broker_name,
            func.count(Property.id).label("listing_count"),
            func.min(Property.price).label("min_price"),
            func.max(Property.price).label("max_price"),
            func.avg(Property.price).label("avg_price"),
            func.max(Property.listing_date).label("latest_listing"),
        )
        .where(
            and_(
                Property.locality_id == loc.id,
                Property.is_active == True,
                Property.listed_by == ListedBy.OWNER,
                Property.broker_name.isnot(None),
            )
        )
        .group_by(Property.broker_name)
        .order_by(desc("listing_count"), desc("latest_listing"))
        .limit(5)
    )
    owner_res = await session.execute(owner_q)
    owners = owner_res.all()

    return {
        "locality_name": loc.canonical_name,
        "zone": zone.lower(),
        "top_brokers": [
            {
                "rank": i + 1,
                "name": b.broker_name,
                "agency": b.agency_name,
                "listing_count": b.listing_count,
                "min_price": round(b.min_price, 0) if b.min_price else 0,
                "max_price": round(b.max_price, 0) if b.max_price else 0,
                "avg_price": round(b.avg_price, 0) if b.avg_price else 0,
            }
            for i, b in enumerate(brokers)
        ],
        "top_owners": [
            {
                "rank": i + 1,
                "name": o.broker_name,
                "listing_count": o.listing_count,
                "min_price": round(o.min_price, 0) if o.min_price else 0,
                "max_price": round(o.max_price, 0) if o.max_price else 0,
                "avg_price": round(o.avg_price, 0) if o.avg_price else 0,
            }
            for i, o in enumerate(owners)
        ],
    }


def _prop_to_dict(p: Property) -> dict:
    """Convert Property ORM to rich dict for zone drill-down response."""
    return {
        "id": p.id,
        "price": p.price,
        "price_per_sqft": p.price_per_sqft,
        "listing_type": p.listing_type.value if p.listing_type else None,
        "plot_size_sqft": p.plot_size_sqft,
        "carpet_area_sqft": p.carpet_area_sqft,
        "super_buildup_area_sqft": p.super_buildup_area_sqft,
        "bhk_type": p.bhk_type,
        "property_type": p.property_type.value if p.property_type else None,
        "furnishing": p.furnishing.value if p.furnishing else None,
        "possession_status": p.possession_status.value if p.possession_status else None,
        "floor_number": p.floor_number,
        "total_floors": p.total_floors,
        "facing": p.facing,
        "builder_name": p.builder_name,
        "project_name": p.project_name,
        "rera_id": p.rera_id,
        "rera_registered": p.rera_registered,
        "amenities": p.amenities or [],
        "description": p.description,
        "address": p.address,
        "listed_by": p.listed_by.value if p.listed_by else "broker",
        "broker_name": p.broker_name,
        "agency_name": p.agency_name,
        "contact_phone": p.contact_phone,
        "primary_source": p.primary_source.value if p.primary_source else "unknown",
        "source_url": p.source_url,
        "listing_date": p.listing_date.isoformat() if p.listing_date else None,
        "last_seen_date": p.last_seen_date.isoformat() if p.last_seen_date else None,
        "locality_name": p.locality.canonical_name if p.locality else None,
        "zone": p.zone.value if p.zone else None,
    }
