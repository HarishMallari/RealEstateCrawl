"""
Seed the database with realistic social-sourced demo data.
Run from backend/ directory:  python seed_social_data.py
"""
import uuid
import random
import hashlib
from datetime import datetime, timedelta

# ── bootstrap path ──
import sys, pathlib
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))

from app.database import SyncSessionLocal, sync_engine, Base
from app.models.social import SocialListing, SocialChannelConfig, SocialSource, DataConfidence

random.seed(123)
NOW = datetime.utcnow()
_uid = lambda: str(uuid.uuid4())

# ── Localities ───────────────────────────────────────────────
LOCALITIES = [
    ("Whitefield", "east"), ("Sarjapur Road", "east"), ("Marathahalli", "east"),
    ("KR Puram", "east"), ("Varthur", "east"), ("Bellandur", "east"),
    ("HSR Layout", "south"), ("BTM Layout", "south"), ("Jayanagar", "south"),
    ("JP Nagar", "south"), ("Banashankari", "south"), ("Electronic City", "south"),
    ("Hebbal", "north"), ("Yelahanka", "north"), ("Devanahalli", "north"),
    ("Thanisandra", "north"), ("Hennur", "north"),
    ("Rajajinagar", "west"), ("Malleshwaram", "west"), ("Yeshwanthpur", "west"),
    ("Indiranagar", "central"), ("Koramangala", "central"), ("MG Road", "central"),
]

BHK_OPTIONS = ["1 BHK", "2 BHK", "3 BHK", "4 BHK", "5 BHK"]
BHK_WEIGHTS = [0.1, 0.35, 0.35, 0.15, 0.05]

PROPERTY_TYPES = ["apartment", "villa", "independent_house", "plot", "penthouse", "row_house"]
PROP_WEIGHTS = [0.5, 0.15, 0.1, 0.15, 0.05, 0.05]

POSSESSION = ["ready_to_move", "under_construction", "new_launch"]
POSS_WEIGHTS = [0.5, 0.35, 0.15]

ZONE_PRICE = {
    "central": (9000, 20000),
    "south": (6000, 15000),
    "east": (5000, 12000),
    "north": (4000, 10000),
    "west": (5500, 12000),
}

AREA_RANGES = {
    "1 BHK": (450, 750),
    "2 BHK": (800, 1400),
    "3 BHK": (1200, 2200),
    "4 BHK": (1800, 3500),
    "5 BHK": (2500, 5000),
}

# ── Telegram Groups ─────────────────────────────────────────
TELEGRAM_GROUPS = [
    "Bangalore Real Estate Hub", "Whitefield Property Buy/Sell",
    "Sarjapur Road Flats", "HSR Layout Homes", "Electronic City Properties",
    "Bangalore Plots & Land", "NRI Bangalore Property", "Koramangala Flats Group",
]

WHATSAPP_GROUPS = [
    "Bangalore Property Deals", "Whitefield Homes Group",
    "HSR BTM Property", "Sarjapur Road Buyers", "South Bangalore Homes",
    "NRI Property Bangalore",
]

FACEBOOK_GROUPS = [
    "Bangalore Real Estate - Buy Sell Rent", "Bangalore Property Buy Sell",
    "Whitefield Bangalore Real Estate", "Bangalore Flats & Flatmates",
]

REDDIT_SUBS = ["r/bangalore", "r/indianrealestate"]
TWITTER_ACCOUNTS = ["@blr_property", "@bangalorehomes", "@realestate_blr"]
YOUTUBE_CHANNELS = ["Bangalore Property Tours", "Flat Reviews India", "RE Guru South"]

# ── Poster Names ─────────────────────────────────────────────
OWNER_NAMES = [
    "Ramesh Kumar", "Sunita Verma", "Rohan Iyer", "Kavitha M", "Anand Patel",
    "Deepa Reddy", "Suresh N", "Rekha Bhat", "Naveen Gowda", "Priya Rao",
    "Harish Shah", "Meena Kumari", "Anil Shetty", "Geetha R", "Vijay Kamath",
    "Chitra S", "Prasad Hegde", "Uma Girish", "Ashok Murthy", "Lalitha Y",
]

BROKER_NAMES = [
    "Rajesh - ABC Realty", "PropZone Agents", "HomeKey Consultants",
    "Metro Realty Suresh", "BLR Property Hub", "Agent Vikram",
    "NestFinders Priya", "Prime Properties Ravi", "Quick Homes Bangalore",
    "PropertyWala Amit",
]

# ── Message Templates ─────────────────────────────────────────

def _gen_owner_msg(locality, bhk, area, price_cr, prop_type, phone):
    templates = [
        f"Direct owner selling {bhk} {prop_type} in {locality}. {area} sqft, ₹{price_cr} Cr. No brokers please. Contact: {phone}",
        f"My {bhk} flat in {locality} for sale. {area} sqft at {price_cr} crore. Owner direct. Call {phone}",
        f"Selling my property - {bhk} {prop_type}, {locality}. Area: {area} sft. Price: Rs {price_cr} Cr. Direct owner {phone}",
        f"{bhk} {prop_type} for sale in {locality}. {area} sqft, asking ₹{price_cr}Cr. I am the owner. No brokerage. Reach me at {phone}",
        f"Urgent sale: {bhk} {prop_type} at {locality}. Built-up {area} sqft. Price {price_cr} Cr negotiable. Owner: {phone}",
    ]
    return random.choice(templates)


def _gen_broker_msg(locality, bhk, area, price_cr, prop_type, phone):
    templates = [
        f"Available: {bhk} {prop_type} in {locality}. {area} sqft at ₹{price_cr} Cr. Multiple options available. Call for details: {phone}",
        f"Premium {bhk} {prop_type} - {locality}. Area {area} sft. Price: Rs {price_cr} crore. Agent contact: {phone}. More units available.",
        f"Best deal! {bhk} in {locality}, {area} sqft, ₹{price_cr}Cr. 0% brokerage for buyers! Call now: {phone}",
        f"🏠 {bhk} {prop_type} | {locality} | {area} sqft | ₹{price_cr} Cr | Ready to move | Contact: {phone} | 50+ options",
        f"[HOT DEAL] {bhk} {prop_type} at {locality}. {area} sqft only ₹{price_cr} Cr. We have multiple properties. Ring: {phone}",
    ]
    return random.choice(templates)


def _gen_phone():
    prefix = random.choice(["98", "99", "88", "97", "96", "70", "73", "78", "91", "87"])
    return f"+91{prefix}{random.randint(10000000, 99999999)}"


def _fingerprint(locality, bhk, area, price, phone):
    raw = f"{locality or ''}-{bhk or ''}-{area or ''}-{price or ''}-{phone or ''}"
    return hashlib.sha256(raw.encode()).hexdigest()[:32]


def seed_social_data():
    """Insert ~120 social listings across platforms."""
    session = SyncSessionLocal()

    try:
        # Check if already seeded
        count = session.query(SocialListing).count()
        if count > 0:
            print(f"Social data already seeded ({count} listings). Skipping.")
            return

        listings = []
        channels_data = []

        # ---------- Telegram listings (35) ----------
        for i in range(35):
            loc_name, zone = random.choice(LOCALITIES)
            bhk = random.choices(BHK_OPTIONS, weights=BHK_WEIGHTS, k=1)[0]
            prop_type = random.choices(PROPERTY_TYPES, weights=PROP_WEIGHTS, k=1)[0]
            poss = random.choices(POSSESSION, weights=POSS_WEIGHTS, k=1)[0]
            area = random.randint(*AREA_RANGES[bhk])
            ppsf = random.randint(*ZONE_PRICE[zone])
            price = round(area * ppsf, -4)
            price_cr = round(price / 10_000_000, 2)
            phone = _gen_phone()
            is_owner = random.random() < 0.4
            group = random.choice(TELEGRAM_GROUPS)
            poster = random.choice(OWNER_NAMES) if is_owner else random.choice(BROKER_NAMES)
            posted = NOW - timedelta(hours=random.randint(1, 720))

            if is_owner:
                raw_text = _gen_owner_msg(loc_name, bhk, area, price_cr, prop_type, phone)
            else:
                raw_text = _gen_broker_msg(loc_name, bhk, area, price_cr, prop_type, phone)

            # Confidence: 70% high, 20% medium, 10% low
            conf = random.choices([DataConfidence.HIGH, DataConfidence.MEDIUM, DataConfidence.LOW],
                                  weights=[0.7, 0.2, 0.1], k=1)[0]

            listing = SocialListing(
                id=_uid(),
                source_platform=SocialSource.TELEGRAM,
                source_group=group,
                source_url=f"https://t.me/{group.lower().replace(' ', '_')}/{random.randint(100, 9999)}",
                source_message_id=str(random.randint(10000, 99999)),
                posted_by=poster,
                posted_at=posted,
                price=price,
                price_per_sqft=ppsf,
                area_sqft=area,
                bhk_type=bhk,
                property_type=prop_type,
                possession_status=poss,
                locality=loc_name,
                zone=zone,
                listed_by="owner" if is_owner else "broker",
                contact_name=poster.split(" - ")[0] if " - " in poster else poster,
                contact_phone=phone,
                raw_text=raw_text,
                extracted_data={"price": price, "area": area, "bhk": bhk, "locality": loc_name},
                confidence=conf,
                fingerprint=_fingerprint(loc_name, bhk, area, price, phone),
                created_at=posted,
                updated_at=posted,
            )
            listings.append(listing)

        # ---------- WhatsApp listings (25) ----------
        for i in range(25):
            loc_name, zone = random.choice(LOCALITIES)
            bhk = random.choices(BHK_OPTIONS, weights=BHK_WEIGHTS, k=1)[0]
            prop_type = random.choices(PROPERTY_TYPES, weights=PROP_WEIGHTS, k=1)[0]
            poss = random.choices(POSSESSION, weights=POSS_WEIGHTS, k=1)[0]
            area = random.randint(*AREA_RANGES[bhk])
            ppsf = random.randint(*ZONE_PRICE[zone])
            price = round(area * ppsf, -4)
            price_cr = round(price / 10_000_000, 2)
            phone = _gen_phone()
            is_owner = random.random() < 0.5
            group = random.choice(WHATSAPP_GROUPS)
            poster = random.choice(OWNER_NAMES) if is_owner else random.choice(BROKER_NAMES)
            posted = NOW - timedelta(hours=random.randint(1, 480))

            if is_owner:
                raw_text = _gen_owner_msg(loc_name, bhk, area, price_cr, prop_type, phone)
            else:
                raw_text = _gen_broker_msg(loc_name, bhk, area, price_cr, prop_type, phone)

            conf = random.choices([DataConfidence.HIGH, DataConfidence.MEDIUM, DataConfidence.LOW],
                                  weights=[0.6, 0.25, 0.15], k=1)[0]

            listing = SocialListing(
                id=_uid(),
                source_platform=SocialSource.WHATSAPP,
                source_group=group,
                posted_by=poster,
                posted_at=posted,
                price=price,
                price_per_sqft=ppsf,
                area_sqft=area,
                bhk_type=bhk,
                property_type=prop_type,
                possession_status=poss,
                locality=loc_name,
                zone=zone,
                listed_by="owner" if is_owner else "broker",
                contact_name=poster.split(" - ")[0] if " - " in poster else poster,
                contact_phone=phone,
                raw_text=raw_text,
                extracted_data={"price": price, "area": area, "bhk": bhk, "locality": loc_name},
                confidence=conf,
                fingerprint=_fingerprint(loc_name, bhk, area, price, phone),
                created_at=posted,
                updated_at=posted,
            )
            listings.append(listing)

        # ---------- Facebook Group listings (20) ----------
        for i in range(20):
            loc_name, zone = random.choice(LOCALITIES)
            bhk = random.choices(BHK_OPTIONS, weights=BHK_WEIGHTS, k=1)[0]
            prop_type = random.choices(PROPERTY_TYPES, weights=PROP_WEIGHTS, k=1)[0]
            poss = random.choices(POSSESSION, weights=POSS_WEIGHTS, k=1)[0]
            area = random.randint(*AREA_RANGES[bhk])
            ppsf = random.randint(*ZONE_PRICE[zone])
            price = round(area * ppsf, -4)
            price_cr = round(price / 10_000_000, 2)
            phone = _gen_phone()
            is_owner = random.random() < 0.45
            group = random.choice(FACEBOOK_GROUPS)
            poster = random.choice(OWNER_NAMES) if is_owner else random.choice(BROKER_NAMES)
            posted = NOW - timedelta(hours=random.randint(1, 600))

            if is_owner:
                raw_text = _gen_owner_msg(loc_name, bhk, area, price_cr, prop_type, phone)
            else:
                raw_text = _gen_broker_msg(loc_name, bhk, area, price_cr, prop_type, phone)

            conf = random.choices([DataConfidence.HIGH, DataConfidence.MEDIUM, DataConfidence.LOW],
                                  weights=[0.5, 0.3, 0.2], k=1)[0]

            listing = SocialListing(
                id=_uid(),
                source_platform=SocialSource.FACEBOOK_GROUP,
                source_group=group,
                source_url=f"https://www.facebook.com/groups/{group.lower().replace(' ', '').replace('-','')}/posts/{random.randint(100000, 999999)}",
                posted_by=poster,
                posted_at=posted,
                price=price,
                price_per_sqft=ppsf,
                area_sqft=area,
                bhk_type=bhk,
                property_type=prop_type,
                possession_status=poss,
                locality=loc_name,
                zone=zone,
                listed_by="owner" if is_owner else "broker",
                contact_name=poster.split(" - ")[0] if " - " in poster else poster,
                contact_phone=phone,
                raw_text=raw_text,
                extracted_data={"price": price, "area": area, "bhk": bhk, "locality": loc_name},
                confidence=conf,
                fingerprint=_fingerprint(loc_name, bhk, area, price, phone),
                created_at=posted,
                updated_at=posted,
            )
            listings.append(listing)

        # ---------- Reddit listings (10) ----------
        for i in range(10):
            loc_name, zone = random.choice(LOCALITIES)
            bhk = random.choices(BHK_OPTIONS, weights=BHK_WEIGHTS, k=1)[0]
            prop_type = random.choices(PROPERTY_TYPES, weights=PROP_WEIGHTS, k=1)[0]
            area = random.randint(*AREA_RANGES[bhk])
            ppsf = random.randint(*ZONE_PRICE[zone])
            price = round(area * ppsf, -4)
            price_cr = round(price / 10_000_000, 2)
            phone = _gen_phone()
            sub = random.choice(REDDIT_SUBS)
            poster = f"u/{random.choice(['property_seeker', 'blr_home_buyer', 'nri_investor', 'first_time_buyer', 'bangalore_resident', 'flat_hunter'])}"
            posted = NOW - timedelta(hours=random.randint(1, 336))

            raw_text = f"Looking to sell my {bhk} {prop_type} in {loc_name}. Area is {area} sqft. Asking price ₹{price_cr} Cr. DM for details or call {phone}"

            listing = SocialListing(
                id=_uid(),
                source_platform=SocialSource.REDDIT,
                source_group=sub,
                source_url=f"https://www.reddit.com/{sub}/comments/{uuid.uuid4().hex[:6]}/",
                posted_by=poster,
                posted_at=posted,
                price=price,
                price_per_sqft=ppsf,
                area_sqft=area,
                bhk_type=bhk,
                property_type=prop_type,
                locality=loc_name,
                zone=zone,
                listed_by="owner",
                contact_phone=phone,
                raw_text=raw_text,
                extracted_data={"price": price, "area": area, "bhk": bhk, "locality": loc_name},
                confidence=DataConfidence.MEDIUM,
                fingerprint=_fingerprint(loc_name, bhk, area, price, phone),
                created_at=posted,
                updated_at=posted,
            )
            listings.append(listing)

        # ---------- Twitter listings (8) ----------
        for i in range(8):
            loc_name, zone = random.choice(LOCALITIES)
            bhk = random.choices(BHK_OPTIONS, weights=BHK_WEIGHTS, k=1)[0]
            area = random.randint(*AREA_RANGES[bhk])
            ppsf = random.randint(*ZONE_PRICE[zone])
            price = round(area * ppsf, -4)
            price_cr = round(price / 10_000_000, 2)
            poster = random.choice(TWITTER_ACCOUNTS)
            posted = NOW - timedelta(hours=random.randint(1, 168))

            raw_text = f"🏠 {bhk} apartment in {loc_name} | {area} sqft | ₹{price_cr} Cr | #BangaloreRealEstate #PropertyForSale"

            listing = SocialListing(
                id=_uid(),
                source_platform=SocialSource.TWITTER,
                source_url=f"https://twitter.com/i/web/status/{random.randint(10**17, 10**18)}",
                posted_by=poster,
                posted_at=posted,
                price=price,
                price_per_sqft=ppsf,
                area_sqft=area,
                bhk_type=bhk,
                property_type="apartment",
                locality=loc_name,
                zone=zone,
                listed_by="broker",
                raw_text=raw_text,
                extracted_data={"price": price, "area": area, "bhk": bhk, "locality": loc_name},
                confidence=DataConfidence.LOW,
                fingerprint=_fingerprint(loc_name, bhk, area, price, None),
                created_at=posted,
                updated_at=posted,
            )
            listings.append(listing)

        # ---------- YouTube listings (7) ----------
        for i in range(7):
            loc_name, zone = random.choice(LOCALITIES)
            bhk = random.choices(BHK_OPTIONS, weights=BHK_WEIGHTS, k=1)[0]
            prop_type = random.choices(PROPERTY_TYPES, weights=PROP_WEIGHTS, k=1)[0]
            area = random.randint(*AREA_RANGES[bhk])
            ppsf = random.randint(*ZONE_PRICE[zone])
            price = round(area * ppsf, -4)
            price_cr = round(price / 10_000_000, 2)
            channel = random.choice(YOUTUBE_CHANNELS)
            posted = NOW - timedelta(hours=random.randint(24, 720))

            raw_text = f"{bhk} {prop_type} Tour in {loc_name} | {area} sqft | Price ₹{price_cr} Cr | Full Walkthrough"

            listing = SocialListing(
                id=_uid(),
                source_platform=SocialSource.YOUTUBE,
                source_url=f"https://www.youtube.com/watch?v={uuid.uuid4().hex[:11]}",
                posted_by=channel,
                posted_at=posted,
                price=price,
                price_per_sqft=ppsf,
                area_sqft=area,
                bhk_type=bhk,
                property_type=prop_type,
                locality=loc_name,
                zone=zone,
                listed_by="broker",
                raw_text=raw_text,
                extracted_data={"price": price, "area": area, "bhk": bhk, "locality": loc_name},
                confidence=DataConfidence.MEDIUM,
                fingerprint=_fingerprint(loc_name, bhk, area, price, None),
                created_at=posted,
                updated_at=posted,
            )
            listings.append(listing)

        # ---------- Instagram listings (8) ----------
        for i in range(8):
            loc_name, zone = random.choice(LOCALITIES)
            bhk = random.choices(BHK_OPTIONS, weights=BHK_WEIGHTS, k=1)[0]
            area = random.randint(*AREA_RANGES[bhk])
            ppsf = random.randint(*ZONE_PRICE[zone])
            price = round(area * ppsf, -4)
            price_cr = round(price / 10_000_000, 2)
            phone = _gen_phone()
            posted = NOW - timedelta(hours=random.randint(1, 480))

            raw_text = f"✨ Premium {bhk} flat in {loc_name}\n📐 {area} sqft\n💰 ₹{price_cr} Cr\n📞 DM or call {phone}\n#bangaloreproperty #realestate #bangalorehomes"

            listing = SocialListing(
                id=_uid(),
                source_platform=SocialSource.INSTAGRAM,
                source_group=f"#bangaloreproperty",
                source_url=f"https://www.instagram.com/p/{uuid.uuid4().hex[:10]}/",
                posted_by=random.choice(["@blr_homes", "@property_bangalore", "@realestate_deals_blr"]),
                posted_at=posted,
                price=price,
                price_per_sqft=ppsf,
                area_sqft=area,
                bhk_type=bhk,
                property_type="apartment",
                locality=loc_name,
                zone=zone,
                listed_by="broker",
                contact_phone=phone,
                raw_text=raw_text,
                extracted_data={"price": price, "area": area, "bhk": bhk, "locality": loc_name},
                confidence=DataConfidence.MEDIUM,
                fingerprint=_fingerprint(loc_name, bhk, area, price, phone),
                created_at=posted,
                updated_at=posted,
            )
            listings.append(listing)

        # ---------- OLX listings (7) ----------
        for i in range(7):
            loc_name, zone = random.choice(LOCALITIES)
            bhk = random.choices(BHK_OPTIONS, weights=BHK_WEIGHTS, k=1)[0]
            prop_type = random.choices(PROPERTY_TYPES, weights=PROP_WEIGHTS, k=1)[0]
            area = random.randint(*AREA_RANGES[bhk])
            ppsf = random.randint(*ZONE_PRICE[zone])
            price = round(area * ppsf, -4)
            price_cr = round(price / 10_000_000, 2)
            phone = _gen_phone()
            posted = NOW - timedelta(hours=random.randint(1, 360))

            raw_text = f"{bhk} {prop_type} for sale in {loc_name} - {area} sqft - ₹{price_cr} Cr"

            listing = SocialListing(
                id=_uid(),
                source_platform=SocialSource.OLX,
                source_url=f"https://www.olx.in/item/{uuid.uuid4().hex[:8]}",
                posted_by=random.choice(OWNER_NAMES),
                posted_at=posted,
                price=price,
                price_per_sqft=ppsf,
                area_sqft=area,
                bhk_type=bhk,
                property_type=prop_type,
                locality=loc_name,
                zone=zone,
                listed_by=random.choice(["owner", "broker"]),
                contact_phone=phone,
                raw_text=raw_text,
                extracted_data={"price": price, "area": area, "bhk": bhk, "locality": loc_name},
                confidence=DataConfidence.HIGH,
                fingerprint=_fingerprint(loc_name, bhk, area, price, phone),
                created_at=posted,
                updated_at=posted,
            )
            listings.append(listing)

        # Shuffle for variety
        random.shuffle(listings)

        session.add_all(listings)
        print(f"Inserted {len(listings)} social listings")

        # ---------- Channel configs ----------
        all_tg_groups = TELEGRAM_GROUPS
        for g in all_tg_groups:
            channels_data.append(SocialChannelConfig(
                id=_uid(),
                platform=SocialSource.TELEGRAM,
                channel_name=g,
                channel_id=g.lower().replace(' ', '_').replace('/', '_'),
                channel_url=f"https://t.me/{g.lower().replace(' ', '_')}",
                is_active=True,
                last_checked_at=NOW - timedelta(minutes=random.randint(5, 120)),
                total_messages_processed=random.randint(50, 500),
                total_listings_extracted=random.randint(5, 50),
            ))

        for g in WHATSAPP_GROUPS:
            channels_data.append(SocialChannelConfig(
                id=_uid(),
                platform=SocialSource.WHATSAPP,
                channel_name=g,
                channel_id=None,
                is_active=True,
                last_checked_at=NOW - timedelta(hours=random.randint(1, 48)),
                total_messages_processed=random.randint(20, 200),
                total_listings_extracted=random.randint(3, 30),
            ))

        for g in FACEBOOK_GROUPS:
            channels_data.append(SocialChannelConfig(
                id=_uid(),
                platform=SocialSource.FACEBOOK_GROUP,
                channel_name=g,
                channel_url=f"https://www.facebook.com/groups/{g.lower().replace(' ', '').replace('-','')}",
                is_active=True,
                last_checked_at=NOW - timedelta(hours=random.randint(1, 72)),
                total_messages_processed=random.randint(30, 300),
                total_listings_extracted=random.randint(5, 40),
            ))

        for sub in REDDIT_SUBS:
            channels_data.append(SocialChannelConfig(
                id=_uid(),
                platform=SocialSource.REDDIT,
                channel_name=sub,
                channel_url=f"https://www.reddit.com/{sub}",
                is_active=True,
                last_checked_at=NOW - timedelta(hours=random.randint(1, 24)),
                total_messages_processed=random.randint(10, 100),
                total_listings_extracted=random.randint(2, 15),
            ))

        session.add_all(channels_data)
        print(f"Inserted {len(channels_data)} channel configs")

        session.commit()
        print("Social seed data committed!")

    except Exception as e:
        session.rollback()
        print(f"Error: {e}")
        raise
    finally:
        session.close()


if __name__ == "__main__":
    # Create tables if needed
    from app.models.social import SocialListing, SocialChannelConfig  # noqa
    import app.models  # noqa
    Base.metadata.create_all(bind=sync_engine)
    seed_social_data()
