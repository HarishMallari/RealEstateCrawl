"""
Locality API endpoints — locality search, stats, comparison.
"""
from typing import Optional, List
from fastapi import APIRouter, Depends, Query, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func
from sqlalchemy.orm import joinedload

from app.database import get_async_session
from app.models.locality import Locality, LocalityStat, LocalityAlias
from app.models.property import Property, BangaloreZone
from app.api.schemas import LocalityResponse, LocalityStatResponse, LocalityCompareRequest, LocalityCompareResponse
from app.pipeline.locality_normalizer import get_normalizer

router = APIRouter(prefix="/localities")


@router.get("", response_model=List[LocalityResponse])
async def list_localities(
    zone: Optional[str] = None,
    search: Optional[str] = None,
    session: AsyncSession = Depends(get_async_session),
):
    """List all canonical Bangalore localities with optional zone filter."""
    query = select(Locality).options(joinedload(Locality.aliases))

    if zone:
        try:
            query = query.where(Locality.zone == BangaloreZone(zone.lower()))
        except ValueError:
            pass

    if search:
        query = query.where(Locality.canonical_name.ilike(f"%{search}%"))

    result = await session.execute(query)
    localities = result.unique().scalars().all()

    return [
        LocalityResponse(
            id=loc.id,
            canonical_name=loc.canonical_name,
            zone=loc.zone.value,
            pincode=loc.pincode,
            latitude=loc.latitude,
            longitude=loc.longitude,
            nearest_metro_station=loc.nearest_metro_station,
            metro_distance_km=loc.metro_distance_km,
            nearest_it_park=loc.nearest_it_park,
            it_park_distance_km=loc.it_park_distance_km,
            infrastructure_score=loc.infrastructure_score,
            upcoming_infra=loc.upcoming_infra or {},
            aliases=[a.alias_name for a in loc.aliases],
        )
        for loc in localities
    ]


@router.get("/search")
async def search_localities(
    q: str = Query(..., min_length=2),
):
    """Search localities using fuzzy matching."""
    normalizer = get_normalizer()
    results = normalizer.search(q, limit=10)
    return {
        "query": q,
        "results": [
            {"name": name, "score": score}
            for name, score in results
        ],
    }


@router.get("/normalize")
async def normalize_locality(
    name: str = Query(..., min_length=2),
):
    """Normalize a locality name to its canonical form."""
    normalizer = get_normalizer()
    canonical, zone, confidence = normalizer.normalize(name)
    return {
        "input": name,
        "canonical_name": canonical,
        "zone": zone,
        "confidence": round(confidence, 3),
    }


@router.get("/stats", response_model=List[LocalityStatResponse])
async def get_locality_stats(
    zone: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    sort_by: str = Query("avg_price_per_sqft", pattern="^(avg_price_per_sqft|total_listings|price_change_3m_pct|price_change_1y_pct)$"),
    session: AsyncSession = Depends(get_async_session),
):
    """Get aggregated statistics for localities."""
    query = (
        select(LocalityStat)
        .join(Locality)
        .order_by(LocalityStat.computed_at.desc())
    )

    if zone:
        try:
            query = query.where(Locality.zone == BangaloreZone(zone.lower()))
        except ValueError:
            pass

    # Get latest stats per locality using distinct on
    result = await session.execute(query.limit(limit * 2))
    stats = result.scalars().all()

    # Deduplicate to latest per locality
    seen = set()
    unique_stats = []
    for s in stats:
        if s.locality_id not in seen:
            seen.add(s.locality_id)
            unique_stats.append(s)

    unique_stats = unique_stats[:limit]

    responses = []
    for s in unique_stats:
        loc = await session.get(Locality, s.locality_id)
        if loc:
            responses.append(LocalityStatResponse(
                locality_name=loc.canonical_name,
                zone=loc.zone.value,
                avg_price_per_sqft=s.avg_price_per_sqft,
                median_price_per_sqft=s.median_price_per_sqft,
                min_price_per_sqft=s.min_price_per_sqft,
                max_price_per_sqft=s.max_price_per_sqft,
                total_listings=s.total_listings,
                price_change_1m_pct=s.price_change_1m_pct,
                price_change_3m_pct=s.price_change_3m_pct,
                price_change_6m_pct=s.price_change_6m_pct,
                price_change_1y_pct=s.price_change_1y_pct,
                stats_by_bhk=s.stats_by_bhk or {},
                computed_at=s.computed_at,
            ))

    return responses


@router.post("/compare", response_model=LocalityCompareResponse)
async def compare_localities(
    request: LocalityCompareRequest,
    session: AsyncSession = Depends(get_async_session),
):
    """Compare up to 5 localities head-to-head on price, growth, infrastructure."""
    normalizer = get_normalizer()
    results = []

    for loc_name in request.localities:
        canonical, zone, confidence = normalizer.normalize(loc_name)
        if not canonical:
            continue

        loc_result = await session.execute(
            select(Locality).where(Locality.canonical_name == canonical)
        )
        locality = loc_result.scalar_one_or_none()
        if not locality:
            continue

        stat_result = await session.execute(
            select(LocalityStat)
            .where(LocalityStat.locality_id == locality.id)
            .order_by(LocalityStat.computed_at.desc())
            .limit(1)
        )
        stat = stat_result.scalar_one_or_none()

        results.append(LocalityStatResponse(
            locality_name=canonical,
            zone=zone or "unknown",
            avg_price_per_sqft=stat.avg_price_per_sqft if stat else None,
            median_price_per_sqft=stat.median_price_per_sqft if stat else None,
            min_price_per_sqft=stat.min_price_per_sqft if stat else None,
            max_price_per_sqft=stat.max_price_per_sqft if stat else None,
            total_listings=stat.total_listings if stat else 0,
            price_change_1m_pct=stat.price_change_1m_pct if stat else None,
            price_change_3m_pct=stat.price_change_3m_pct if stat else None,
            price_change_6m_pct=stat.price_change_6m_pct if stat else None,
            price_change_1y_pct=stat.price_change_1y_pct if stat else None,
            stats_by_bhk=stat.stats_by_bhk if stat else {},
            computed_at=stat.computed_at if stat else None,
        ))

    return LocalityCompareResponse(localities=results)


@router.get("/{locality_name}/infrastructure")
async def get_locality_infrastructure(
    locality_name: str,
    session: AsyncSession = Depends(get_async_session),
):
    """Get infrastructure details for a locality including metro, IT parks, upcoming projects."""
    normalizer = get_normalizer()
    canonical, zone, confidence = normalizer.normalize(locality_name)

    if not canonical:
        raise HTTPException(status_code=404, detail=f"Locality '{locality_name}' not found")

    result = await session.execute(
        select(Locality).where(Locality.canonical_name == canonical)
    )
    locality = result.scalar_one_or_none()
    if not locality:
        raise HTTPException(status_code=404, detail="Locality not found in database")

    return {
        "locality": canonical,
        "zone": zone,
        "infrastructure": {
            "nearest_metro_station": locality.nearest_metro_station,
            "metro_distance_km": locality.metro_distance_km,
            "nearest_it_park": locality.nearest_it_park,
            "it_park_distance_km": locality.it_park_distance_km,
            "infrastructure_score": locality.infrastructure_score,
            "major_landmarks": locality.major_landmarks,
            "upcoming_infra": locality.upcoming_infra,
        },
    }
