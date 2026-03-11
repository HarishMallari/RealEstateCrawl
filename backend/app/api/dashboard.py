"""
Dashboard API endpoints — summary stats, price distributions, trends, heatmaps.
"""
from typing import Optional, List
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, text, case, Integer
from datetime import datetime, timedelta

from app.database import get_async_session
from app.models.property import Property, PriceHistory, BangaloreZone, Platform
from app.models.locality import Locality, LocalityStat
from app.models.scrape_log import ScrapeLog
from app.models.recommendation import MarketAlert
from app.api.schemas import DashboardSummary, PriceDistribution, PriceTrend, HeatmapData

router = APIRouter(prefix="/dashboard")


@router.get("/summary", response_model=DashboardSummary)
async def get_dashboard_summary(
    session: AsyncSession = Depends(get_async_session),
):
    """Get high-level dashboard summary statistics."""
    # Total active properties
    prop_count = await session.execute(
        select(func.count(Property.id)).where(Property.is_active == True)
    )
    total_properties = prop_count.scalar() or 0

    # Total localities
    loc_count = await session.execute(select(func.count(Locality.id)))
    total_localities = loc_count.scalar() or 0

    # Average and median price per sqft
    price_stats = await session.execute(
        select(
            func.avg(Property.price_per_sqft),
        ).where(
            Property.is_active == True,
            Property.price_per_sqft.isnot(None),
            Property.price_per_sqft > 0,
        )
    )
    row = price_stats.one_or_none()
    avg_ppsf = round(row[0], 2) if row and row[0] else None
    median_ppsf = avg_ppsf  # Use avg as proxy when percentile_cont unavailable

    # Active platforms
    platform_count = await session.execute(
        select(func.count(func.distinct(Property.primary_source)))
        .where(Property.is_active == True)
    )
    platforms_active = platform_count.scalar() or 0

    # Last scrape time
    last_scrape = await session.execute(
        select(ScrapeLog.completed_at)
        .where(ScrapeLog.status == "completed")
        .order_by(ScrapeLog.completed_at.desc())
        .limit(1)
    )
    last_scrape_time = last_scrape.scalar_one_or_none()

    # Price by zone
    zone_stats = await session.execute(
        select(
            Property.zone,
            func.avg(Property.price_per_sqft),
        )
        .where(Property.is_active == True, Property.price_per_sqft.isnot(None))
        .group_by(Property.zone)
    )
    price_by_zone = {}
    for zone, avg_price in zone_stats.all():
        if zone and avg_price:
            price_by_zone[zone.value] = round(avg_price, 2)

    # Top localities by listing count
    top_locs = await session.execute(
        select(
            Locality.canonical_name,
            func.count(Property.id).label("count"),
            func.avg(Property.price_per_sqft).label("avg_ppsf"),
        )
        .join(Property, Property.locality_id == Locality.id)
        .where(Property.is_active == True)
        .group_by(Locality.canonical_name)
        .order_by(text("count DESC"))
        .limit(10)
    )
    top_localities = [
        {
            "name": name,
            "listing_count": count,
            "avg_price_per_sqft": round(avg, 2) if avg else None,
        }
        for name, count, avg in top_locs.all()
    ]

    # Recent alerts
    alerts_result = await session.execute(
        select(MarketAlert).order_by(MarketAlert.created_at.desc()).limit(5)
    )
    recent_alerts = [
        {
            "type": a.alert_type,
            "severity": a.severity,
            "title": a.title,
            "created_at": a.created_at.isoformat(),
        }
        for a in alerts_result.scalars().all()
    ]

    return DashboardSummary(
        total_properties=total_properties,
        total_localities=total_localities,
        avg_price_per_sqft=avg_ppsf,
        median_price_per_sqft=median_ppsf,
        platforms_active=platforms_active,
        last_scrape_time=last_scrape_time,
        price_by_zone=price_by_zone,
        top_localities=top_localities,
        recent_alerts=recent_alerts,
    )


@router.get("/price-distribution")
async def get_price_distribution(
    locality: Optional[str] = None,
    zone: Optional[str] = None,
    bhk_type: Optional[str] = None,
    bins: int = Query(20, ge=5, le=50),
    session: AsyncSession = Depends(get_async_session),
):
    """Get price per sqft distribution for a locality or zone."""
    query = (
        select(Property.price_per_sqft)
        .where(Property.is_active == True)
        .where(Property.price_per_sqft.isnot(None))
        .where(Property.price_per_sqft > 0)
    )

    label = "All Bangalore"

    if locality:
        query = query.join(Locality).where(Locality.canonical_name.ilike(f"%{locality}%"))
        label = locality

    if zone:
        try:
            query = query.where(Property.zone == BangaloreZone(zone.lower()))
            label = f"{zone.title()} Bangalore"
        except ValueError:
            pass

    if bhk_type:
        query = query.where(Property.bhk_type == bhk_type.upper())

    result = await session.execute(query)
    prices = [r[0] for r in result.all() if r[0]]

    if not prices:
        return {"locality": label, "bins": [], "counts": [], "mean": 0, "median": 0, "std": 0}

    import numpy as np
    arr = np.array(prices)
    counts_arr, bin_edges = np.histogram(arr, bins=bins)

    return PriceDistribution(
        locality=label,
        bins=bin_edges.tolist(),
        counts=counts_arr.tolist(),
        mean=round(float(np.mean(arr)), 2),
        median=round(float(np.median(arr)), 2),
        std=round(float(np.std(arr)), 2),
    )


@router.get("/price-trends")
async def get_price_trends(
    locality: Optional[str] = None,
    period: str = Query("monthly", pattern="^(weekly|monthly)$"),
    months: int = Query(12, ge=1, le=60),
    session: AsyncSession = Depends(get_async_session),
):
    """Get price trend over time for a locality (or all Bangalore if omitted)."""
    locality_id = None
    label = "All Bangalore"

    if locality:
        from app.pipeline.locality_normalizer import get_normalizer
        normalizer = get_normalizer()
        canonical, _, _ = normalizer.normalize(locality)
        if not canonical:
            return PriceTrend(locality=locality, dates=[], prices=[], period=period)
        label = canonical
        loc_result = await session.execute(
            select(Locality.id).where(Locality.canonical_name == canonical)
        )
        locality_id = loc_result.scalar_one_or_none()
        if not locality_id:
            return PriceTrend(locality=canonical, dates=[], prices=[], period=period)

    since = datetime.utcnow() - timedelta(days=months * 30)

    if period == "monthly":
        trunc_fn = func.strftime("%Y-%m-01", PriceHistory.recorded_at)
    else:
        trunc_fn = func.strftime("%Y-%m-%d", PriceHistory.recorded_at)

    trend_query = (
        select(
            trunc_fn.label("period"),
            func.avg(PriceHistory.price_per_sqft).label("avg_ppsf"),
        )
        .join(Property, Property.id == PriceHistory.property_id)
        .where(
            PriceHistory.recorded_at >= since,
            PriceHistory.price_per_sqft.isnot(None),
        )
    )

    if locality_id:
        trend_query = trend_query.where(Property.locality_id == locality_id)

    trend_query = trend_query.group_by("period").order_by("period")

    result = await session.execute(trend_query)
    rows = result.all()

    dates = [str(r[0]) if r[0] else "" for r in rows]
    prices = [round(r[1], 2) if r[1] else 0 for r in rows]

    return PriceTrend(locality=label, dates=dates, prices=prices, period=period)


@router.get("/heatmap", response_model=HeatmapData)
async def get_price_heatmap(
    bhk_type: Optional[str] = None,
    property_type: Optional[str] = None,
    session: AsyncSession = Depends(get_async_session),
):
    """
    Get geographic price heatmap data for Bangalore.
    Returns lat/lng points with price intensity.
    """
    query = (
        select(
            Locality.canonical_name,
            Locality.latitude,
            Locality.longitude,
            func.avg(Property.price_per_sqft).label("avg_ppsf"),
            func.count(Property.id).label("count"),
        )
        .join(Property, Property.locality_id == Locality.id)
        .where(
            Property.is_active == True,
            Property.price_per_sqft.isnot(None),
            Locality.latitude.isnot(None),
            Locality.longitude.isnot(None),
        )
    )

    if bhk_type:
        query = query.where(Property.bhk_type == bhk_type.upper())
    if property_type:
        query = query.where(Property.property_type == property_type)

    query = query.group_by(Locality.canonical_name, Locality.latitude, Locality.longitude)

    result = await session.execute(query)
    rows = result.all()

    points = [
        {
            "locality": row[0],
            "lat": row[1],
            "lng": row[2],
            "price_per_sqft": round(row[3], 2) if row[3] else 0,
            "listing_count": row[4],
        }
        for row in rows
        if row[1] and row[2]
    ]

    return HeatmapData(points=points)


@router.get("/platform-comparison")
async def get_platform_comparison(
    locality: Optional[str] = None,
    session: AsyncSession = Depends(get_async_session),
):
    """Compare average prices across platforms for a locality or all Bangalore."""
    query = (
        select(
            Property.primary_source,
            func.avg(Property.price_per_sqft).label("avg_ppsf"),
            func.count(Property.id).label("count"),
            func.min(Property.price_per_sqft).label("min_ppsf"),
            func.max(Property.price_per_sqft).label("max_ppsf"),
        )
        .where(
            Property.is_active == True,
            Property.price_per_sqft.isnot(None),
        )
    )

    if locality:
        from app.pipeline.locality_normalizer import get_normalizer
        normalizer = get_normalizer()
        canonical, _, _ = normalizer.normalize(locality)
        if canonical:
            query = query.join(Locality).where(Locality.canonical_name == canonical)

    query = query.group_by(Property.primary_source)
    result = await session.execute(query)
    rows = result.all()

    return {
        "platforms": {
            row[0].value: {
                "avg_price_per_sqft": round(row[1], 2) if row[1] else None,
                "listing_count": row[2],
                "min_price_per_sqft": round(row[3], 2) if row[3] else None,
                "max_price_per_sqft": round(row[4], 2) if row[4] else None,
            }
            for row in rows
            if row[0]
        }
    }


@router.get("/rera-compliance")
async def get_rera_compliance_stats(
    session: AsyncSession = Depends(get_async_session),
):
    """Get RERA compliance statistics across listings."""
    total = await session.execute(
        select(func.count(Property.id)).where(Property.is_active == True)
    )
    total_count = total.scalar() or 0

    rera_registered = await session.execute(
        select(func.count(Property.id)).where(
            Property.is_active == True,
            Property.rera_registered == True,
        )
    )
    rera_count = rera_registered.scalar() or 0

    rera_by_zone = await session.execute(
        select(
            Property.zone,
            func.count(Property.id).label("total"),
            func.sum(case((Property.rera_registered == True, 1), else_=0)).label("rera"),
        )
        .where(Property.is_active == True)
        .group_by(Property.zone)
    )

    zones = {}
    for zone, total_z, rera_z in rera_by_zone.all():
        if zone:
            zones[zone.value] = {
                "total": total_z,
                "rera_registered": rera_z or 0,
                "compliance_pct": round((rera_z or 0) / total_z * 100, 1) if total_z > 0 else 0,
            }

    return {
        "total_properties": total_count,
        "rera_registered": rera_count,
        "compliance_pct": round(rera_count / total_count * 100, 1) if total_count > 0 else 0,
        "by_zone": zones,
    }


@router.get("/data-freshness")
async def get_data_freshness(
    session: AsyncSession = Depends(get_async_session),
):
    """Get data freshness indicators — when each platform was last scraped."""
    result = await session.execute(
        select(
            ScrapeLog.platform,
            func.max(ScrapeLog.completed_at).label("last_scrape"),
            func.max(ScrapeLog.total_listings_found).label("last_count"),
        )
        .where(ScrapeLog.status == "completed")
        .group_by(ScrapeLog.platform)
    )

    return {
        "platforms": {
            row[0].value: {
                "last_scraped": row[1].isoformat() if row[1] else None,
                "last_listing_count": row[2] or 0,
                "is_stale": (datetime.utcnow() - row[1]).days > 7 if row[1] else True,
            }
            for row in result.all()
            if row[0]
        }
    }
