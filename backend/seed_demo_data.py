"""
Seed the database with realistic Bangalore real estate demo data.
Run from backend/ directory:  python seed_demo_data.py
"""
import uuid
import random
import hashlib
from datetime import datetime, timedelta

# ── bootstrap path so 'app' package is importable ──
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from app.database import SyncSessionLocal, sync_engine, Base
from app.models.property import (
    Property, PriceHistory, RawListing,
    PropertyType, FurnishingStatus, PossessionStatus, ListingType,
    BangaloreZone, Platform, ListedBy,
)
from app.models.locality import Locality, LocalityStat
from app.models.recommendation import BuyScore, MarketAlert
from app.models.scrape_log import ScrapeLog

random.seed(42)
NOW = datetime.utcnow()

# ── helpers ──────────────────────────────────────────────────
_uid = lambda: str(uuid.uuid4())

PLATFORMS = list(Platform)
PROPERTY_TYPES = [PropertyType.APARTMENT, PropertyType.VILLA, PropertyType.INDEPENDENT_HOUSE,
                  PropertyType.PENTHOUSE, PropertyType.ROW_HOUSE, PropertyType.STUDIO]
FURNISHING = list(FurnishingStatus)
POSSESSION = [PossessionStatus.READY_TO_MOVE, PossessionStatus.UNDER_CONSTRUCTION, PossessionStatus.UPCOMING]
BHK_OPTIONS = ["1 BHK", "2 BHK", "3 BHK", "4 BHK", "5 BHK"]
FACING = ["North", "South", "East", "West", "NE", "NW", "SE", "SW"]

BUILDERS = [
    "Prestige Group", "Brigade Group", "Sobha Limited", "Godrej Properties",
    "Puravankara", "Salarpuria Sattva", "Embassy Group", "Total Environment",
    "Mantri Developers", "Provident Housing", "Raheja Developers", "DLF",
    "Shapoorji Pallonji", "Mahindra Lifespaces", "Assetz Property Group",
    "Tata Housing", "Rohan Builders", "Adarsh Developers", "Sumadhura Group",
    "Shriram Properties",
]

PROJECTS = [
    "Prestige Lakeside Habitat", "Brigade Eden Water", "Sobha Dream Acres",
    "Godrej Splendour", "Purva Grand Bay", "Salarpuria Greenage",
    "Embassy Lake Terraces", "Total Environment Pursuit of a Butterfly",
    "Mantri Serenity", "Provident Sunworth", "Sobha Silicon Oasis",
    "Brigade Cornerstone Utopia", "Prestige Shantiniketan",
    "Salarpuria Sattva Magnificia", "Adarsh Palm Retreat",
    "Tata Promont", "Rohan Upavan", "Sumadhura Acropolis",
    "Shriram Greenfield", "Assetz MarQ",
]

AMENITIES_POOL = [
    "Swimming Pool", "Gym", "Clubhouse", "Power Backup", "Parking",
    "Children Play Area", "Garden", "Jogging Track", "Rainwater Harvesting",
    "Security", "CCTV", "Intercom", "Lift", "Visitor Parking",
    "Badminton Court", "Tennis Court", "Basketball Court", "Indoor Games",
    "Library", "Multipurpose Hall", "Cafeteria", "Fire Safety",
    "Gated Community", "EV Charging", "Solar Panels",
]

# Listed-by / broker / owner names
BROKER_AGENTS = [
    ("Rajesh Kumar", "ABC Realty"),
    ("Suresh Reddy", "XYZ Properties"),
    ("Priya Sharma", "HomeWise Realtors"),
    ("Vikram Singh", "Metro Realty Solutions"),
    ("Anita Desai", "NestFinder Agents"),
    ("Amit Joshi", "Prime Property Consultants"),
    ("Sneha Nair", "BangaloreHomes Realty"),
    ("Karthik Rao", "Silicon Valley Realtors"),
    ("Deepa Menon", "Urban Nest Agency"),
    ("Ravi Prakash", "Golden Key Properties"),
    ("Manoj Gupta", "Cornerstone Realty Group"),
    ("Lakshmi Bhat", "South Star Properties"),
    ("Arjun Hegde", "Namma Realty"),
    ("Fatima Sheikh", "Prestige Property Advisors"),
    ("Sanjay Patil", "ValueMax Realtors"),
]

OWNER_NAMES = [
    "Ramesh Iyer", "Sunil Verma", "Padma Raghavan", "Anil Kumar",
    "Kavitha Rao", "Mohan Das", "Geetha Reddy", "Venkatesh Murthy",
    "Sunita Hegde", "Prasad Kamath", "Naveen Gowda", "Chitra R",
    "Harish Pai", "Deepak Shenoy", "Meena Kumari", "Vinay Kulkarni",
    "Suma N", "Ashok Shetty", "Rekha Bhat", "Girish Rao",
]

# Price ranges per zone (per sqft)
ZONE_PRICE_RANGE = {
    BangaloreZone.CENTRAL: (8000, 22000),
    BangaloreZone.SOUTH:   (6000, 16000),
    BangaloreZone.EAST:    (4500, 13000),
    BangaloreZone.NORTH:   (4000, 10000),
    BangaloreZone.WEST:    (5000, 12000),
}

BHK_AREA = {
    "1 BHK": (450, 700),
    "2 BHK": (850, 1300),
    "3 BHK": (1200, 2200),
    "4 BHK": (2000, 3500),
    "5 BHK": (3000, 5000),
}


def _fingerprint(locality_name, bhk, area, builder):
    raw = f"{locality_name}|{bhk}|{area}|{builder}"
    return hashlib.sha256(raw.encode()).hexdigest()[:64]


def seed():
    Base.metadata.create_all(sync_engine)
    session = SyncSessionLocal()

    try:
        # Check if already seeded
        existing = session.query(Property).count()
        if existing > 0:
            print(f"Database already has {existing} properties. To re-seed, delete realestate.db first.")
            return

        # ── Fetch localities ──
        localities = session.query(Locality).all()
        if not localities:
            print("ERROR: No localities found. Run the backend first to seed localities.")
            return

        loc_map = {loc.canonical_name: loc for loc in localities}
        print(f"Found {len(localities)} localities")

        all_properties = []
        all_price_history = []
        all_buy_scores = []
        all_scrape_logs = []
        all_locality_stats = []
        all_alerts = []

        # ── Generate properties per locality ──
        for loc in localities:
            zone = loc.zone
            price_lo, price_hi = ZONE_PRICE_RANGE.get(zone, (5000, 12000))
            num_props = random.randint(8, 25)

            for _ in range(num_props):
                bhk = random.choice(BHK_OPTIONS)
                area_lo, area_hi = BHK_AREA[bhk]
                sba = round(random.uniform(area_lo, area_hi), 0)
                carpet = round(sba * random.uniform(0.65, 0.80), 0)
                ppsf = round(random.uniform(price_lo, price_hi), 2)
                price = round(ppsf * sba, 0)

                platform = random.choice(PLATFORMS)
                prop_type = random.choice(PROPERTY_TYPES)
                furnishing = random.choice(FURNISHING)
                possession = random.choice(POSSESSION)
                builder = random.choice(BUILDERS)
                project = random.choice(PROJECTS)
                rera = random.random() < 0.55
                rera_id = f"PRM/KA/RERA/1251/{random.randint(2020,2025)}/{random.randint(10000,99999)}" if rera else None

                listing_days_ago = random.randint(1, 180)
                listing_date = NOW - timedelta(days=listing_days_ago)
                last_seen_days = random.randint(0, min(7, listing_days_ago))
                last_seen = NOW - timedelta(days=last_seen_days)

                amenities = random.sample(AMENITIES_POOL, random.randint(5, 15))
                floor = random.randint(1, 30)
                total_floors = random.randint(floor, 35)

                # Broker / Owner assignment
                roll = random.random()
                if roll < 0.55:
                    lb = ListedBy.BROKER
                    agent = random.choice(BROKER_AGENTS)
                    b_name = agent[0]
                    a_name = agent[1]
                elif roll < 0.85:
                    lb = ListedBy.OWNER
                    b_name = random.choice(OWNER_NAMES)
                    a_name = None
                else:
                    lb = ListedBy.BUILDER
                    b_name = builder
                    a_name = builder

                contact = f"+91 {random.randint(70000, 99999)} {random.randint(10000, 99999)}"

                pid = _uid()
                fp = _fingerprint(loc.canonical_name, bhk, sba, builder)

                prop = Property(
                    id=pid,
                    price=price,
                    price_per_sqft=ppsf,
                    listing_type=ListingType.SALE,
                    carpet_area_sqft=carpet,
                    super_buildup_area_sqft=sba,
                    locality_id=loc.id,
                    zone=zone,
                    address=f"{project}, {loc.canonical_name}, Bangalore",
                    latitude=loc.latitude + random.uniform(-0.01, 0.01) if loc.latitude else None,
                    longitude=loc.longitude + random.uniform(-0.01, 0.01) if loc.longitude else None,
                    bhk_type=bhk,
                    property_type=prop_type,
                    furnishing=furnishing,
                    possession_status=possession,
                    floor_number=floor,
                    total_floors=total_floors,
                    facing=random.choice(FACING),
                    builder_name=builder,
                    project_name=project,
                    rera_id=rera_id,
                    rera_registered=rera,
                    amenities=amenities,
                    description=f"Beautiful {bhk} {prop_type.value} in {project}, {loc.canonical_name}. "
                                f"{'Fully furnished' if furnishing == FurnishingStatus.FULLY_FURNISHED else 'Well maintained'} "
                                f"property with {len(amenities)} amenities.",
                    listed_by=lb,
                    broker_name=b_name,
                    agency_name=a_name,
                    contact_phone=contact,
                    primary_source=platform,
                    source_url=f"https://{platform.value}.com/listing/{pid[:8]}",
                    listing_date=listing_date,
                    last_seen_date=last_seen,
                    is_active=random.random() < 0.90,
                    fingerprint=fp + _uid()[:8],  # ensure unique
                    created_at=listing_date,
                    updated_at=last_seen,
                )
                all_properties.append(prop)

                # ── Price History (3-8 records per property) ──
                num_history = random.randint(3, 8)
                for h in range(num_history):
                    days_back = listing_days_ago - (h * (listing_days_ago // max(num_history, 1)))
                    hist_date = NOW - timedelta(days=max(days_back, 0))
                    price_variation = random.uniform(-0.05, 0.08)
                    hist_ppsf = round(ppsf * (1 + price_variation * (num_history - h) / num_history), 2)

                    all_price_history.append(PriceHistory(
                        id=_uid(),
                        property_id=pid,
                        price=round(hist_ppsf * sba, 0),
                        price_per_sqft=hist_ppsf,
                        source=platform,
                        recorded_at=hist_date,
                    ))

                # ── BuyScore for ~60% of properties ──
                if random.random() < 0.60:
                    total_score = round(random.uniform(30, 95), 1)
                    is_undervalued = total_score >= 75 and random.random() < 0.4
                    is_overpriced = total_score <= 40 and random.random() < 0.5

                    all_buy_scores.append(BuyScore(
                        id=_uid(),
                        property_id=pid,
                        total_score=total_score,
                        price_vs_market_score=round(random.uniform(20, 100), 1),
                        appreciation_score=round(random.uniform(20, 100), 1),
                        plot_value_score=round(random.uniform(20, 100), 1),
                        amenity_score=round(random.uniform(30, 100), 1),
                        platform_price_diff_score=round(random.uniform(10, 100), 1),
                        rera_compliance_score=90.0 if rera else round(random.uniform(0, 30), 1),
                        builder_reputation_score=round(random.uniform(40, 100), 1),
                        transit_proximity_score=round(random.uniform(20, 100), 1),
                        infrastructure_score=round(random.uniform(20, 100), 1),
                        is_undervalued=is_undervalued,
                        is_overpriced=is_overpriced,
                        is_best_value=total_score >= 85,
                        is_emerging_locality=random.random() < 0.15,
                        buy_timing=random.choice(["buy_now", "wait_3m", "wait_6m"]),
                        timing_reason=random.choice([
                            "Prices trending upward; buy before further increase",
                            "Market correction expected; wait for better entry point",
                            "Metro phase 2 completion will boost prices - buy now",
                            "New supply coming; prices may soften",
                            "Strong rental demand supports current pricing",
                            "IT corridor expansion driving appreciation",
                        ]),
                        lowest_price_platform=random.choice(PLATFORMS),
                        price_difference_pct=round(random.uniform(-15, 20), 1),
                        score_breakdown={
                            "price_weight": 0.25,
                            "appreciation_weight": 0.20,
                            "infrastructure_weight": 0.15,
                            "amenity_weight": 0.10,
                            "rera_weight": 0.10,
                            "builder_weight": 0.10,
                            "transit_weight": 0.10,
                        },
                        computed_at=NOW - timedelta(hours=random.randint(1, 72)),
                    ))

        # ── Locality Stats ──
        for loc in localities:
            loc_props = [p for p in all_properties if p.locality_id == loc.id and p.is_active]
            if not loc_props:
                continue

            prices = [p.price_per_sqft for p in loc_props if p.price_per_sqft]
            if not prices:
                continue

            import statistics
            avg_ppsf = round(statistics.mean(prices), 2)
            med_ppsf = round(statistics.median(prices), 2)

            # Generate stats for multiple BHK types
            stats_by_bhk = {}
            for bhk_val in BHK_OPTIONS:
                bhk_props = [p for p in loc_props if p.bhk_type == bhk_val]
                if bhk_props:
                    bhk_prices = [p.price_per_sqft for p in bhk_props if p.price_per_sqft]
                    if bhk_prices:
                        stats_by_bhk[bhk_val] = {
                            "avg_price_per_sqft": round(statistics.mean(bhk_prices), 2),
                            "count": len(bhk_props),
                        }

            all_locality_stats.append(LocalityStat(
                id=_uid(),
                locality_id=loc.id,
                avg_price_per_sqft=avg_ppsf,
                median_price_per_sqft=med_ppsf,
                min_price_per_sqft=round(min(prices), 2),
                max_price_per_sqft=round(max(prices), 2),
                std_dev_price_per_sqft=round(statistics.stdev(prices), 2) if len(prices) > 1 else 0,
                avg_price=round(statistics.mean([p.price for p in loc_props if p.price]), 0),
                median_price=round(statistics.median([p.price for p in loc_props if p.price]), 0),
                total_listings=len(loc_props),
                new_listings_count=len([p for p in loc_props if (NOW - p.listing_date).days <= 7]),
                price_change_1m_pct=round(random.uniform(-3, 8), 1),
                price_change_3m_pct=round(random.uniform(-5, 15), 1),
                price_change_6m_pct=round(random.uniform(-2, 20), 1),
                price_change_1y_pct=round(random.uniform(2, 30), 1),
                stats_by_bhk=stats_by_bhk,
                computed_at=NOW - timedelta(hours=random.randint(1, 24)),
            ))

        # ── Scrape Logs ──
        for platform in PLATFORMS:
            for days_ago in [0, 1, 3, 7]:
                plat_props = [p for p in all_properties if p.primary_source == platform]
                started = NOW - timedelta(days=days_ago, hours=random.randint(0, 5))
                duration = round(random.uniform(120, 600), 1)

                all_scrape_logs.append(ScrapeLog(
                    id=_uid(),
                    platform=platform,
                    started_at=started,
                    completed_at=started + timedelta(seconds=duration),
                    status="completed",
                    total_listings_found=len(plat_props) + random.randint(10, 50),
                    new_listings=random.randint(2, 20),
                    updated_listings=random.randint(5, 30),
                    errors_count=random.randint(0, 3),
                    error_details=[],
                    duration_seconds=duration,
                ))

        # ── Market Alerts ──
        alert_templates = [
            ("price_drop", "high", "Significant Price Drop in {loc}",
             "Average price per sqft dropped {pct}% in the last week. Potential buying opportunity."),
            ("trend_change", "medium", "Price Trend Reversal in {loc}",
             "After 3 months of increase, prices are now showing signs of correction in {loc}."),
            ("new_listing", "info", "New Premium Listing in {loc}",
             "A {bhk} by {builder} has been listed at {price} - below locality average."),
            ("price_drop", "medium", "Below-Market Listing in {loc}",
             "New listing priced {pct}% below locality average. Could be a great deal."),
            ("trend_change", "high", "Rapid Appreciation in {loc}",
             "Prices increased {pct}% in 30 days. Highest growth rate across Bangalore."),
            ("price_drop", "info", "Price Reduced: {project} in {loc}",
             "Seller reduced asking price by {pct}%. Now at {price}."),
            ("trend_change", "medium", "Metro Impact: {loc} Prices Rising",
             "Namma Metro Phase 2 progress boosting {loc} prices. {pct}% up this quarter."),
            ("new_listing", "info", "RERA Verified Project in {loc}",
             "{builder} launched RERA-verified {bhk} units starting from {price}."),
        ]

        for i in range(25):
            template = random.choice(alert_templates)
            loc = random.choice(localities)
            bhk = random.choice(BHK_OPTIONS)
            builder = random.choice(BUILDERS)
            pct = round(random.uniform(3, 18), 1)
            price_ = random.choice(["45 Lac", "65 Lac", "1.2 Cr", "85 Lac", "2.1 Cr", "1.5 Cr"])

            all_alerts.append(MarketAlert(
                id=_uid(),
                alert_type=template[0],
                severity=template[1],
                title=template[2].format(loc=loc.canonical_name, bhk=bhk, builder=builder,
                                         project=random.choice(PROJECTS), pct=pct, price=price_),
                description=template[3].format(loc=loc.canonical_name, bhk=bhk, builder=builder,
                                               pct=pct, price=price_),
                locality_name=loc.canonical_name,
                extra_data={"pct_change": pct, "zone": loc.zone.value},
                created_at=NOW - timedelta(hours=random.randint(1, 168)),
                is_read=random.random() < 0.3,
            ))

        # ── Bulk insert ──
        print(f"Inserting {len(all_properties)} properties...")
        session.bulk_save_objects(all_properties)
        session.flush()

        print(f"Inserting {len(all_price_history)} price history records...")
        session.bulk_save_objects(all_price_history)

        print(f"Inserting {len(all_buy_scores)} buy scores...")
        session.bulk_save_objects(all_buy_scores)

        print(f"Inserting {len(all_locality_stats)} locality stats...")
        session.bulk_save_objects(all_locality_stats)

        print(f"Inserting {len(all_scrape_logs)} scrape logs...")
        session.bulk_save_objects(all_scrape_logs)

        print(f"Inserting {len(all_alerts)} market alerts...")
        session.bulk_save_objects(all_alerts)

        session.commit()

        # Summary
        total_rera = sum(1 for p in all_properties if p.rera_registered)
        print(f"\n{'='*50}")
        print(f"SEED COMPLETE")
        print(f"{'='*50}")
        print(f"Properties:      {len(all_properties)}")
        print(f"  RERA registered: {total_rera} ({total_rera*100//len(all_properties)}%)")
        print(f"Price History:   {len(all_price_history)}")
        print(f"Buy Scores:      {len(all_buy_scores)}")
        print(f"Locality Stats:  {len(all_locality_stats)}")
        print(f"Scrape Logs:     {len(all_scrape_logs)}")
        print(f"Market Alerts:   {len(all_alerts)}")
        print(f"{'='*50}")

    except Exception as e:
        session.rollback()
        print(f"ERROR: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    seed()
