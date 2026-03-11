"""
Buy Score Recommender — computes a 0-100 "Buy Score" for each property
with 9 component sub-scores, identifies undervalued/overpriced listings,
and generates timing recommendations.

Component weights (total = 100):
  1. Price Competitiveness   — 20
  2. Location Score          — 15
  3. Infrastructure Score    — 12
  4. Growth Potential         — 12
  5. Property Quality         — 10
  6. Market Timing            — 10
  7. RERA Compliance          — 8
  8. Builder Reputation       — 8
  9. Cross-Platform Value     — 5
"""
from typing import Dict, List, Optional, Any
from datetime import datetime, timedelta
from sqlalchemy import select, func, and_
from sqlalchemy.orm import Session

from app.models.property import (
    Property, PropertyType, FurnishingStatus,
    PossessionStatus, BangaloreZone, Platform,
)
from app.models.locality import Locality, LocalityStat
from app.models.recommendation import BuyScore, MarketAlert


class BuyScoreEngine:
    """
    Calculates Buy Scores for properties and identifies market opportunities.
    """

    # Sub-score weights
    WEIGHTS = {
        "price_competitiveness": 20,
        "location_score": 15,
        "infrastructure_score": 12,
        "growth_potential": 12,
        "property_quality": 10,
        "market_timing": 10,
        "rera_compliance": 8,
        "builder_reputation": 8,
        "cross_platform_value": 5,
    }

    def compute_buy_score(
        self,
        property_id: int,
        session: Session,
    ) -> Optional[Dict[str, Any]]:
        """Compute Buy Score for a single property. Returns score dict."""
        prop = session.get(Property, property_id)
        if not prop or not prop.price:
            return None

        scores = {}
        scores["price_competitiveness"] = self._score_price_competitiveness(
            prop, session
        )
        scores["location_score"] = self._score_location(prop, session)
        scores["infrastructure_score"] = self._score_infrastructure(prop, session)
        scores["growth_potential"] = self._score_growth(prop, session)
        scores["property_quality"] = self._score_quality(prop)
        scores["market_timing"] = self._score_market_timing(prop, session)
        scores["rera_compliance"] = self._score_rera(prop)
        scores["builder_reputation"] = self._score_builder(prop, session)
        scores["cross_platform_value"] = self._score_cross_platform(prop, session)

        # Weighted total
        total = sum(
            scores[k] * (self.WEIGHTS[k] / 100) for k in self.WEIGHTS
        )
        total = round(min(100, max(0, total)), 1)

        # Flags
        is_undervalued = scores["price_competitiveness"] >= 75
        is_overpriced = scores["price_competitiveness"] <= 25
        is_best_value = total >= 80

        # Timing recommendation
        timing = self._timing_recommendation(scores, prop)

        # Persist
        buy_score = BuyScore(
            property_id=property_id,
            total_score=total,
            price_competitiveness_score=scores["price_competitiveness"],
            location_score=scores["location_score"],
            infrastructure_score=scores["infrastructure_score"],
            growth_potential_score=scores["growth_potential"],
            property_quality_score=scores["property_quality"],
            market_timing_score=scores["market_timing"],
            rera_compliance_score=scores["rera_compliance"],
            builder_reputation_score=scores["builder_reputation"],
            cross_platform_value_score=scores["cross_platform_value"],
            is_undervalued=is_undervalued,
            is_overpriced=is_overpriced,
            is_best_value=is_best_value,
            timing_recommendation=timing,
        )
        # Upsert — delete old score if exists
        old = session.execute(
            select(BuyScore).where(BuyScore.property_id == property_id)
        ).scalar_one_or_none()
        if old:
            session.delete(old)
            session.flush()
        session.add(buy_score)
        session.commit()

        return {
            "property_id": property_id,
            "total_score": total,
            "components": scores,
            "is_undervalued": is_undervalued,
            "is_overpriced": is_overpriced,
            "is_best_value": is_best_value,
            "timing_recommendation": timing,
        }

    def batch_compute(
        self,
        session: Session,
        limit: int = 500,
    ) -> int:
        """Compute scores for properties that don't have them yet."""
        # Properties without Buy Scores
        subq = select(BuyScore.property_id)
        properties = session.execute(
            select(Property.id)
            .where(Property.price.isnot(None))
            .where(Property.id.notin_(subq))
            .limit(limit)
        ).scalars().all()

        count = 0
        for pid in properties:
            result = self.compute_buy_score(pid, session)
            if result:
                count += 1
        return count

    # ------------------------------------------------------------------
    # Component Scorers (each returns 0–100)
    # ------------------------------------------------------------------

    def _score_price_competitiveness(
        self, prop: Property, session: Session
    ) -> float:
        """
        How competitive is this property's price vs locality average?
        Above-average price → lower score; below-average → higher.
        """
        if not prop.price or not prop.super_built_up_area:
            return 50.0

        price_per_sqft = float(prop.price) / float(prop.super_built_up_area)

        # Get locality median
        stat = session.execute(
            select(LocalityStat).where(
                LocalityStat.locality_name == prop.locality_name
            )
        ).scalar_one_or_none()

        if not stat or not stat.median_price_per_sqft:
            # Compare with zone median
            zone_avg = session.execute(
                select(func.avg(Property.price / Property.super_built_up_area))
                .where(Property.zone == prop.zone)
                .where(Property.super_built_up_area > 0)
            ).scalar()
            median = float(zone_avg) if zone_avg else price_per_sqft
        else:
            median = float(stat.median_price_per_sqft)

        if median <= 0:
            return 50.0

        ratio = price_per_sqft / median
        # ratio < 1 = cheaper than median = good score
        # Sigmoid-like mapping: ratio 0.7 → 90, 1.0 → 50, 1.3 → 10
        score = 100 / (1 + 2.718 ** (5 * (ratio - 1)))
        return round(min(100, max(0, score)), 1)

    def _score_location(self, prop: Property, session: Session) -> float:
        """Score based on zone premium and locality desirability."""
        zone_scores = {
            BangaloreZone.central: 90,
            BangaloreZone.south: 80,
            BangaloreZone.west: 70,
            BangaloreZone.east: 65,
            BangaloreZone.north: 55,
        }
        base = zone_scores.get(prop.zone, 50)

        # Boost for well-known localities
        loc = session.execute(
            select(Locality).where(
                Locality.canonical_name == prop.locality_name
            )
        ).scalar_one_or_none()

        if loc:
            # Proximity to metro
            if loc.metro_station_distance_km:
                if loc.metro_station_distance_km < 1:
                    base += 10
                elif loc.metro_station_distance_km < 3:
                    base += 5

            # Proximity to IT park
            if loc.nearest_it_park_km:
                if loc.nearest_it_park_km < 3:
                    base += 8
                elif loc.nearest_it_park_km < 7:
                    base += 3

        return round(min(100, max(0, base)), 1)

    def _score_infrastructure(self, prop: Property, session: Session) -> float:
        """Score based on existing and upcoming infrastructure."""
        loc = session.execute(
            select(Locality).where(
                Locality.canonical_name == prop.locality_name
            )
        ).scalar_one_or_none()

        if not loc:
            return 40.0

        score = float(loc.infrastructure_score or 50)

        # Boost for upcoming infrastructure
        if loc.upcoming_infra:
            infra = loc.upcoming_infra
            if infra.get("metro_phase"):
                score += 10
            if infra.get("road_widening"):
                score += 5
            if infra.get("flyover"):
                score += 5
            if infra.get("tech_park"):
                score += 8

        return round(min(100, max(0, score)), 1)

    def _score_growth(self, prop: Property, session: Session) -> float:
        """Score based on price appreciation trend."""
        stat = session.execute(
            select(LocalityStat).where(
                LocalityStat.locality_name == prop.locality_name
            )
        ).scalar_one_or_none()

        if not stat:
            return 50.0

        # 1-year growth
        growth_1y = float(stat.price_growth_1y_pct or 0)
        growth_6m = float(stat.price_growth_6m_pct or 0)

        # Higher growth = higher score (capped)
        # 15%+ annual = 100, 0% = 50, negative = lower
        score = 50 + growth_1y * 3.33

        # Boost for accelerating growth (6m > proportional 1y)
        if growth_1y > 0 and growth_6m > growth_1y / 2:
            score += 10

        return round(min(100, max(0, score)), 1)

    def _score_quality(self, prop: Property) -> float:
        """Score based on property attributes."""
        score = 50.0

        # Furnishing
        if prop.furnishing == FurnishingStatus.fully_furnished:
            score += 15
        elif prop.furnishing == FurnishingStatus.semi_furnished:
            score += 8

        # Possession
        if prop.possession_status == PossessionStatus.ready_to_move:
            score += 10
        elif prop.possession_status == PossessionStatus.under_construction:
            score += 3

        # Age
        if prop.age_of_property is not None:
            if prop.age_of_property <= 2:
                score += 10
            elif prop.age_of_property <= 5:
                score += 7
            elif prop.age_of_property <= 10:
                score += 3

        # Floor preference (mid-floors are premium)
        if prop.floor_number and prop.total_floors:
            ratio = prop.floor_number / max(prop.total_floors, 1)
            if 0.3 <= ratio <= 0.7:
                score += 5
            if prop.total_floors >= 10:
                score += 3  # Hi-rise premium

        # Bathrooms relative to BHK
        if prop.bhk and prop.bathrooms:
            if prop.bathrooms >= prop.bhk:
                score += 5

        return round(min(100, max(0, score)), 1)

    def _score_market_timing(self, prop: Property, session: Session) -> float:
        """Score based on whether it's a good time to buy in this locality."""
        stat = session.execute(
            select(LocalityStat).where(
                LocalityStat.locality_name == prop.locality_name
            )
        ).scalar_one_or_none()

        score = 50.0

        if stat:
            growth = float(stat.price_growth_1y_pct or 0)
            # Slightly negative/flat growth = good time to buy (dip)
            if -5 <= growth <= 2:
                score = 80  # Buy the dip
            elif 2 < growth <= 8:
                score = 65  # Moderate — still OK
            elif growth > 8:
                score = 40  # Prices hot — might be peaking
            elif growth < -5:
                score = 55  # Falling — risky but could be opportunity

            # Supply indicator — more listings = buyer's market
            if stat.total_listings and stat.total_listings > 100:
                score += 5  # High supply = more negotiation power

        # Recent listing = fresh opportunity
        if prop.first_seen_at:
            days_old = (datetime.utcnow() - prop.first_seen_at).days
            if days_old <= 7:
                score += 10
            elif days_old <= 30:
                score += 5

        return round(min(100, max(0, score)), 1)

    def _score_rera(self, prop: Property) -> float:
        """RERA registered = higher trust."""
        if prop.is_rera_registered:
            if prop.rera_id:
                return 100.0
            return 80.0
        return 30.0

    def _score_builder(self, prop: Property, session: Session) -> float:
        """Score based on builder's portfolio size and track record."""
        if not prop.builder_name:
            return 40.0

        # Count other listings by this builder
        count = session.execute(
            select(func.count(Property.id)).where(
                Property.builder_name == prop.builder_name
            )
        ).scalar() or 0

        # More listings = more established builder
        if count >= 50:
            return 90.0
        elif count >= 20:
            return 75.0
        elif count >= 5:
            return 60.0
        else:
            return 45.0

    def _score_cross_platform(self, prop: Property, session: Session) -> float:
        """Score based on how this property compares across platforms."""
        if not prop.fingerprint:
            return 50.0

        # Find same property on other platforms
        matches = session.execute(
            select(Property.price)
            .where(Property.fingerprint == prop.fingerprint)
            .where(Property.id != prop.id)
            .where(Property.price.isnot(None))
        ).scalars().all()

        if not matches:
            return 50.0

        avg_price = sum(float(p) for p in matches) / len(matches)
        if avg_price <= 0:
            return 50.0

        ratio = float(prop.price) / avg_price
        # If this listing is cheaper than average cross-platform price → good
        if ratio < 0.95:
            return 85.0
        elif ratio <= 1.05:
            return 60.0
        else:
            return 30.0

    # ------------------------------------------------------------------
    # Timing recommendation
    # ------------------------------------------------------------------

    def _timing_recommendation(
        self, scores: Dict[str, float], prop: Property
    ) -> str:
        timing = scores.get("market_timing", 50)
        growth = scores.get("growth_potential", 50)
        price = scores.get("price_competitiveness", 50)

        if timing >= 70 and price >= 60:
            return "Strong Buy — market conditions favorable and price competitive"
        elif timing >= 60 and price >= 50:
            return "Buy — decent window with fair pricing"
        elif growth >= 70 and timing < 60:
            return "Hold — high growth area but prices may be peaking; wait for correction"
        elif price >= 75:
            return "Opportunistic Buy — undervalued property worth considering despite market"
        elif timing < 40 and price < 50:
            return "Wait — overpriced in a hot market; likely to correct"
        else:
            return "Neutral — no strong signal either way"

    # ------------------------------------------------------------------
    # Alert generation
    # ------------------------------------------------------------------

    def generate_alerts(self, session: Session) -> int:
        """Scan for market conditions and generate alerts."""
        alerts_created = 0

        # 1. Undervalued properties alert
        undervalued = session.execute(
            select(BuyScore)
            .where(BuyScore.is_undervalued == True)
            .where(BuyScore.total_score >= 75)
            .order_by(BuyScore.total_score.desc())
            .limit(10)
        ).scalars().all()

        for bs in undervalued:
            alert = MarketAlert(
                alert_type="undervalued_property",
                severity="high",
                title=f"High-value opportunity: Property #{bs.property_id}",
                description=(
                    f"Property scored {bs.total_score}/100 with strong "
                    f"price competitiveness ({bs.price_competitiveness_score}/100)"
                ),
                property_id=bs.property_id,
            )
            session.add(alert)
            alerts_created += 1

        # 2. Locality growth alerts
        growing = session.execute(
            select(LocalityStat)
            .where(LocalityStat.price_growth_6m_pct > 10)
            .order_by(LocalityStat.price_growth_6m_pct.desc())
            .limit(5)
        ).scalars().all()

        for stat in growing:
            alert = MarketAlert(
                alert_type="locality_surge",
                severity="medium",
                title=f"Price surge in {stat.locality_name}",
                description=(
                    f"{stat.locality_name} has seen "
                    f"{stat.price_growth_6m_pct:.1f}% growth in 6 months"
                ),
                locality_name=stat.locality_name,
            )
            session.add(alert)
            alerts_created += 1

        # 3. Price drop alerts
        drops = session.execute(
            select(LocalityStat)
            .where(LocalityStat.price_growth_6m_pct < -5)
            .order_by(LocalityStat.price_growth_6m_pct)
            .limit(5)
        ).scalars().all()

        for stat in drops:
            alert = MarketAlert(
                alert_type="price_drop",
                severity="medium",
                title=f"Price correction in {stat.locality_name}",
                description=(
                    f"{stat.locality_name} prices dropped "
                    f"{abs(stat.price_growth_6m_pct):.1f}% in 6 months — "
                    f"potential buying opportunity"
                ),
                locality_name=stat.locality_name,
            )
            session.add(alert)
            alerts_created += 1

        session.commit()
        return alerts_created


# Module-level singleton
buy_score_engine = BuyScoreEngine()
