"""
Seed Bangalore localities from JSON data into the database.
"""
import json
import os
from pathlib import Path
from sqlalchemy import select, text
from sqlalchemy.orm import Session

from app.models.locality import Locality, LocalityAlias


DATA_DIR = Path(__file__).resolve().parent.parent.parent.parent / "data"
LOCALITIES_FILE = DATA_DIR / "bangalore_localities.json"


def seed_localities(session: Session) -> int:
    """
    Seed localities and aliases from bangalore_localities.json.
    Returns count of newly inserted localities.
    """
    if not LOCALITIES_FILE.exists():
        print(f"[seed] Localities file not found at {LOCALITIES_FILE}")
        return 0

    with open(LOCALITIES_FILE, "r", encoding="utf-8") as f:
        data = json.load(f)

    localities = data if isinstance(data, list) else data.get("localities", [])
    inserted = 0

    for entry in localities:
        canonical = entry.get("canonical_name", "").strip()
        if not canonical:
            continue

        # Check if already exists
        existing = session.execute(
            select(Locality).where(Locality.canonical_name == canonical)
        ).scalar_one_or_none()

        if existing:
            continue

        loc = Locality(
            canonical_name=canonical,
            zone=entry.get("zone"),
            pincode=entry.get("pincode"),
            latitude=entry.get("latitude"),
            longitude=entry.get("longitude"),
            nearest_metro_station=entry.get("nearest_metro_station"),
            metro_distance_km=entry.get("metro_distance_km", entry.get("metro_station_distance_km")),
            nearest_it_park=entry.get("nearest_it_park"),
            it_park_distance_km=entry.get("it_park_distance_km", entry.get("nearest_it_park_km")),
            infrastructure_score=entry.get("infrastructure_score"),
            upcoming_infra=entry.get("upcoming_infra"),
        )
        session.add(loc)
        session.flush()

        # Insert aliases
        aliases = entry.get("aliases", [])
        # Always add canonical name itself as an alias
        all_aliases = list(set([canonical] + aliases))

        for alias in all_aliases:
            alias = alias.strip()
            if not alias:
                continue
            existing_alias = session.execute(
                select(LocalityAlias).where(
                    LocalityAlias.alias_name == alias.lower()
                )
            ).scalar_one_or_none()
            if not existing_alias:
                session.add(
                    LocalityAlias(
                        alias_name=alias.lower(),
                        locality_id=loc.id,
                    )
                )
        inserted += 1

    session.commit()
    print(f"[seed] Inserted {inserted} new localities out of {len(localities)} total.")
    return inserted


async def async_seed_localities():
    """Async wrapper for seeding localities using the sync engine."""
    from app.database import SyncSessionLocal

    session = SyncSessionLocal()
    try:
        return seed_localities(session)
    finally:
        session.close()
