"""
Celery tasks for analytics — stats computation, ML retraining,
Buy Score calculation, alert generation, deduplication.
"""
from datetime import datetime, timedelta
from sqlalchemy import select, func, and_

from app.tasks.celery_app import celery_app
from app.database import sync_session_factory
from app.models.property import Property, BangaloreZone, PriceHistory
from app.models.locality import Locality, LocalityStat


@celery_app.task(name="app.tasks.analytics_tasks.compute_all_locality_stats")
def compute_all_locality_stats():
    """Recompute aggregated statistics for every locality."""
    session = sync_session_factory()
    try:
        localities = session.execute(select(Locality)).scalars().all()
        updated = 0
        for loc in localities:
            _compute_locality_stat(session, loc.canonical_name)
            updated += 1
        session.commit()
        return {"localities_updated": updated}
    finally:
        session.close()


def _compute_locality_stat(session, locality_name: str):
    """Compute or update stats for a single locality."""
    prices = session.execute(
        select(Property.price, Property.super_built_up_area, Property.bhk)
        .where(Property.locality_name == locality_name)
        .where(Property.price.isnot(None))
        .where(Property.super_built_up_area > 0)
    ).all()

    if not prices:
        return

    price_per_sqft_list = [
        float(p[0]) / float(p[1]) for p in prices if p[1] and p[1] > 0
    ]
    if not price_per_sqft_list:
        return

    import numpy as np

    arr = np.array(price_per_sqft_list)

    # BHK breakdown
    bhk_counts = {}
    for _, _, bhk in prices:
        if bhk:
            bhk_counts[str(bhk)] = bhk_counts.get(str(bhk), 0) + 1

    # Growth rates (compare with historical)
    now = datetime.utcnow()
    growth_1y = _compute_growth(session, locality_name, now - timedelta(days=365), now)
    growth_6m = _compute_growth(session, locality_name, now - timedelta(days=180), now)
    growth_3m = _compute_growth(session, locality_name, now - timedelta(days=90), now)

    # Upsert stat
    existing = session.execute(
        select(LocalityStat).where(
            LocalityStat.locality_name == locality_name
        )
    ).scalar_one_or_none()

    if existing:
        stat = existing
    else:
        stat = LocalityStat(locality_name=locality_name)
        session.add(stat)

    stat.total_listings = len(prices)
    stat.avg_price_per_sqft = round(float(np.mean(arr)), 2)
    stat.median_price_per_sqft = round(float(np.median(arr)), 2)
    stat.min_price_per_sqft = round(float(np.min(arr)), 2)
    stat.max_price_per_sqft = round(float(np.max(arr)), 2)
    stat.price_growth_1y_pct = growth_1y
    stat.price_growth_6m_pct = growth_6m
    stat.price_growth_3m_pct = growth_3m
    stat.bhk_breakdown = bhk_counts
    stat.computed_at = now


def _compute_growth(session, locality_name: str, start_date, end_date) -> float:
    """Compute price growth percentage over a period."""
    early = session.execute(
        select(func.avg(Property.price / Property.super_built_up_area))
        .where(Property.locality_name == locality_name)
        .where(Property.super_built_up_area > 0)
        .where(Property.first_seen_at <= start_date + timedelta(days=30))
        .where(Property.first_seen_at >= start_date)
    ).scalar()

    late = session.execute(
        select(func.avg(Property.price / Property.super_built_up_area))
        .where(Property.locality_name == locality_name)
        .where(Property.super_built_up_area > 0)
        .where(Property.first_seen_at <= end_date)
        .where(Property.first_seen_at >= end_date - timedelta(days=30))
    ).scalar()

    if early and late and early > 0:
        return round(((float(late) - float(early)) / float(early)) * 100, 2)
    return 0.0


@celery_app.task(name="app.tasks.analytics_tasks.retrain_price_model")
def retrain_price_model():
    """Retrain the ML price prediction model with latest data."""
    from app.ml.predictor import PricePredictor

    session = sync_session_factory()
    try:
        predictor = PricePredictor()
        metrics = predictor.train(session)
        return {"status": "completed", "metrics": metrics}
    finally:
        session.close()


@celery_app.task(name="app.tasks.analytics_tasks.batch_compute_buy_scores")
def batch_compute_buy_scores(limit: int = 500):
    """Compute Buy Scores for unscored properties."""
    from app.ml.buy_score import BuyScoreEngine

    session = sync_session_factory()
    try:
        engine = BuyScoreEngine()
        count = engine.batch_compute(session, limit=limit)
        return {"scores_computed": count}
    finally:
        session.close()


@celery_app.task(name="app.tasks.analytics_tasks.generate_market_alerts")
def generate_market_alerts():
    """Generate market alerts based on current data."""
    from app.ml.buy_score import BuyScoreEngine

    session = sync_session_factory()
    try:
        engine = BuyScoreEngine()
        count = engine.generate_alerts(session)
        return {"alerts_generated": count}
    finally:
        session.close()


@celery_app.task(name="app.tasks.analytics_tasks.deduplicate_new_properties")
def deduplicate_new_properties():
    """Run deduplication on recently scraped properties."""
    from app.pipeline.deduplicator import PropertyDeduplicator

    session = sync_session_factory()
    try:
        # Get properties added in last 12 hours
        cutoff = datetime.utcnow() - timedelta(hours=12)
        recent = session.execute(
            select(Property)
            .where(Property.first_seen_at >= cutoff)
            .order_by(Property.first_seen_at.desc())
        ).scalars().all()

        if not recent:
            return {"duplicates_merged": 0}

        deduplicator = PropertyDeduplicator()
        merged = 0

        # Check each recent property against existing database
        for prop in recent:
            if not prop.fingerprint:
                data = {
                    "locality_name": prop.locality_name,
                    "super_built_up_area": prop.super_built_up_area,
                    "bhk": prop.bhk,
                    "property_type": (
                        prop.property_type.value if prop.property_type else None
                    ),
                    "price": prop.price,
                    "floor_number": prop.floor_number,
                }
                prop.fingerprint = deduplicator.compute_fingerprint(data)

            # Find potential duplicates
            dupes = session.execute(
                select(Property)
                .where(Property.fingerprint == prop.fingerprint)
                .where(Property.id != prop.id)
            ).scalars().all()

            for dupe in dupes:
                # Keep the one with more data / earlier listing
                if dupe.platform == prop.platform:
                    # Same platform duplicate — merge into older one
                    if dupe.first_seen_at and prop.first_seen_at:
                        if dupe.first_seen_at < prop.first_seen_at:
                            session.delete(prop)
                            merged += 1
                            break
                        else:
                            session.delete(dupe)
                            merged += 1

        session.commit()
        return {"duplicates_merged": merged}
    finally:
        session.close()
