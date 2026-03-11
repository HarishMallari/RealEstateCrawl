"""
Recommendation API endpoints — buy scores, undervalued properties, emerging localities.
"""
from typing import Optional
from fastapi import APIRouter, Depends, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc, func
from sqlalchemy.orm import joinedload

from app.database import get_async_session
from app.models.recommendation import BuyScore, MarketAlert
from app.models.property import Property, BangaloreZone
from app.models.locality import Locality
from app.api.schemas import BuyScoreResponse, RecommendationListResponse

router = APIRouter(prefix="/recommendations")


@router.get("/top-deals", response_model=RecommendationListResponse)
async def get_top_deals(
    zone: Optional[str] = None,
    bhk_type: Optional[str] = None,
    min_score: float = Query(70, ge=0, le=100),
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_async_session),
):
    """Get top property deals ranked by Buy Score."""
    query = (
        select(BuyScore, Property)
        .join(Property)
        .where(BuyScore.total_score >= min_score)
        .where(Property.is_active == True)
        .order_by(desc(BuyScore.total_score))
    )

    if zone:
        try:
            query = query.where(Property.zone == BangaloreZone(zone.lower()))
        except ValueError:
            pass

    if bhk_type:
        query = query.where(Property.bhk_type == bhk_type.upper())

    result = await session.execute(query.limit(limit))
    rows = result.all()

    recommendations = []
    for buy_score, prop in rows:
        loc_name = None
        if prop.locality_id:
            loc = await session.get(Locality, prop.locality_id)
            loc_name = loc.canonical_name if loc else None

        recommendations.append({
            "property_id": str(prop.id),
            "buy_score": buy_score.total_score,
            "price": prop.price,
            "price_per_sqft": prop.price_per_sqft,
            "locality": loc_name,
            "zone": prop.zone.value if prop.zone else None,
            "bhk_type": prop.bhk_type,
            "property_type": prop.property_type.value if prop.property_type else None,
            "is_undervalued": buy_score.is_undervalued,
            "is_best_value": buy_score.is_best_value,
            "is_emerging_locality": buy_score.is_emerging_locality,
            "buy_timing": buy_score.buy_timing,
            "timing_reason": buy_score.timing_reason,
            "source": prop.primary_source.value if prop.primary_source else None,
            "url": prop.source_url,
            "score_breakdown": buy_score.score_breakdown,
        })

    return RecommendationListResponse(total=len(recommendations), recommendations=recommendations)


@router.get("/undervalued")
async def get_undervalued_properties(
    zone: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_async_session),
):
    """Get properties priced below their locality average price/sqft."""
    query = (
        select(BuyScore, Property)
        .join(Property)
        .where(BuyScore.is_undervalued == True)
        .where(Property.is_active == True)
        .order_by(desc(BuyScore.price_vs_market_score))
    )

    if zone:
        try:
            query = query.where(Property.zone == BangaloreZone(zone.lower()))
        except ValueError:
            pass

    result = await session.execute(query.limit(limit))
    rows = result.all()

    return {
        "total": len(rows),
        "properties": [
            {
                "property_id": str(prop.id),
                "buy_score": bs.total_score,
                "price": prop.price,
                "price_per_sqft": prop.price_per_sqft,
                "price_vs_market_score": bs.price_vs_market_score,
                "bhk_type": prop.bhk_type,
                "locality": None,  # Would need join
                "source": prop.primary_source.value if prop.primary_source else None,
            }
            for bs, prop in rows
        ],
    }


@router.get("/overpriced")
async def get_overpriced_properties(
    zone: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_async_session),
):
    """Get properties significantly above market rate."""
    query = (
        select(BuyScore, Property)
        .join(Property)
        .where(BuyScore.is_overpriced == True)
        .where(Property.is_active == True)
        .order_by(desc(BuyScore.price_vs_market_score))
    )

    if zone:
        try:
            query = query.where(Property.zone == BangaloreZone(zone.lower()))
        except ValueError:
            pass

    result = await session.execute(query.limit(limit))
    rows = result.all()

    return {
        "total": len(rows),
        "properties": [
            {
                "property_id": str(prop.id),
                "buy_score": bs.total_score,
                "price": prop.price,
                "price_per_sqft": prop.price_per_sqft,
                "bhk_type": prop.bhk_type,
                "source": prop.primary_source.value if prop.primary_source else None,
            }
            for bs, prop in rows
        ],
    }


@router.get("/emerging-localities")
async def get_emerging_localities(
    limit: int = Query(10, ge=1, le=50),
    session: AsyncSession = Depends(get_async_session),
):
    """
    Suggest Bangalore localities with low current prices but high predicted appreciation.
    Factors: upcoming metro, IT corridor proximity, infrastructure pipeline.
    """
    # Get localities with upcoming infrastructure and low current prices
    result = await session.execute(
        select(Locality)
        .where(Locality.infrastructure_score.isnot(None))
        .order_by(Locality.infrastructure_score.asc())
        .limit(limit * 3)
    )
    localities = result.scalars().all()

    emerging = []
    for loc in localities:
        # Check for upcoming infrastructure
        upcoming = loc.upcoming_infra or {}
        if not upcoming:
            continue

        infra_count = sum(1 for v in upcoming.values() if v)
        if infra_count == 0:
            continue

        emerging.append({
            "locality": loc.canonical_name,
            "zone": loc.zone.value,
            "current_infrastructure_score": loc.infrastructure_score,
            "upcoming_infrastructure": upcoming,
            "metro_distance_km": loc.metro_distance_km,
            "it_park_distance_km": loc.it_park_distance_km,
            "infra_projects_count": infra_count,
            "reason": _generate_emerging_reason(loc),
        })

    # Sort by number of upcoming infra projects
    emerging.sort(key=lambda x: x["infra_projects_count"], reverse=True)

    return {"emerging_localities": emerging[:limit]}


@router.get("/alerts")
async def get_market_alerts(
    limit: int = Query(20, ge=1, le=100),
    alert_type: Optional[str] = None,
    session: AsyncSession = Depends(get_async_session),
):
    """Get recent market alerts (price drops, trend changes, etc.)."""
    query = select(MarketAlert).order_by(desc(MarketAlert.created_at))

    if alert_type:
        query = query.where(MarketAlert.alert_type == alert_type)

    result = await session.execute(query.limit(limit))
    alerts = result.scalars().all()

    return {
        "alerts": [
            {
                "id": str(a.id),
                "type": a.alert_type,
                "severity": a.severity,
                "title": a.title,
                "description": a.description,
                "locality": a.locality_name,
                "created_at": a.created_at.isoformat(),
            }
            for a in alerts
        ]
    }


def _generate_emerging_reason(locality: Locality) -> str:
    """Generate human-readable reason for why a locality is emerging."""
    reasons = []
    upcoming = locality.upcoming_infra or {}

    if upcoming.get("metro_phase2"):
        reasons.append("Namma Metro Phase 2 connectivity coming")
    if upcoming.get("metro_phase3"):
        reasons.append("Namma Metro Phase 3 planned")
    if upcoming.get("peripheral_ring_road"):
        reasons.append("Peripheral Ring Road access")
    if upcoming.get("suburban_rail"):
        reasons.append("Suburban rail connectivity planned")
    if upcoming.get("airport_rail"):
        reasons.append("Airport rail link planned")
    if upcoming.get("flyover") or upcoming.get("flyover_extension"):
        reasons.append("New flyover/elevated road")
    if upcoming.get("it_investment_region"):
        reasons.append("IT Investment Region development")
    if upcoming.get("metro_extension"):
        reasons.append("Metro line extension planned")

    if locality.metro_distance_km and locality.metro_distance_km > 5:
        reasons.append(f"Currently {locality.metro_distance_km}km from metro - new connectivity will boost prices")

    return "; ".join(reasons) if reasons else "Multiple infrastructure developments planned"
