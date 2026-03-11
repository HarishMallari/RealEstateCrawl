"""
Celery tasks for web scraping — trigger platform scrapers,
process raw listings through the data pipeline.
"""
import asyncio
import traceback
from datetime import datetime
from typing import Optional, List

from app.tasks.celery_app import celery_app
from app.database import sync_session_factory
from app.models.property import Platform, Property
from app.models.scrape_log import ScrapeLog
from app.scrapers import get_scraper, get_all_scrapers
from app.pipeline.data_cleaner import DataCleaner
from app.pipeline.deduplicator import PropertyDeduplicator


def _run_async(coro):
    """Helper to run async code from sync Celery tasks."""
    loop = asyncio.new_event_loop()
    try:
        return loop.run_until_complete(coro)
    finally:
        loop.close()


@celery_app.task(name="app.tasks.scrape_tasks.run_scraper_task", bind=True)
def run_scraper_task(self, platform_name: str, max_pages: int = 5):
    """
    Run a single platform scraper, process results through data pipeline,
    and persist to database.
    """
    start_time = datetime.utcnow()
    session = sync_session_factory()

    try:
        platform = Platform(platform_name)
    except ValueError:
        return {"error": f"Unknown platform: {platform_name}"}

    scrape_log = ScrapeLog(
        platform=platform,
        status="running",
        started_at=start_time,
    )
    session.add(scrape_log)
    session.commit()

    try:
        # 1. Run scraper (async)
        scraper = get_scraper(platform_name)
        if not scraper:
            raise ValueError(f"No scraper registered for {platform_name}")

        raw_listings = _run_async(
            scraper.scrape(
                city="bangalore",
                max_pages=max_pages,
            )
        )

        scrape_log.total_listings_found = len(raw_listings)

        # 2. Clean + normalize each listing
        cleaner = DataCleaner()
        deduplicator = PropertyDeduplicator()
        new_count = 0
        updated_count = 0
        error_count = 0

        for raw in raw_listings:
            try:
                cleaned = cleaner.clean(raw)
                cleaned["platform"] = platform_name

                # Check for existing property via fingerprint
                fingerprint = deduplicator.compute_fingerprint(cleaned)
                existing = session.query(Property).filter(
                    Property.fingerprint == fingerprint,
                    Property.platform == platform,
                ).first()

                if existing:
                    # Update price if changed
                    new_price = cleaned.get("price")
                    if new_price and new_price != existing.price:
                        existing.price = new_price
                        existing.last_seen_at = datetime.utcnow()
                        updated_count += 1
                    else:
                        existing.last_seen_at = datetime.utcnow()
                else:
                    # Insert new property
                    prop = Property(
                        platform=platform,
                        platform_listing_id=cleaned.get("platform_listing_id"),
                        url=cleaned.get("url"),
                        title=cleaned.get("title"),
                        description=cleaned.get("description"),
                        price=cleaned.get("price"),
                        price_per_sqft=cleaned.get("price_per_sqft"),
                        super_built_up_area=cleaned.get("super_built_up_area"),
                        built_up_area=cleaned.get("built_up_area"),
                        carpet_area=cleaned.get("carpet_area"),
                        bhk=cleaned.get("bhk"),
                        bathrooms=cleaned.get("bathrooms"),
                        property_type=cleaned.get("property_type"),
                        furnishing=cleaned.get("furnishing"),
                        possession_status=cleaned.get("possession_status"),
                        floor_number=cleaned.get("floor_number"),
                        total_floors=cleaned.get("total_floors"),
                        facing=cleaned.get("facing"),
                        age_of_property=cleaned.get("age_of_property"),
                        builder_name=cleaned.get("builder_name"),
                        project_name=cleaned.get("project_name"),
                        address=cleaned.get("address"),
                        locality_name=cleaned.get("locality_name"),
                        zone=cleaned.get("zone"),
                        pincode=cleaned.get("pincode"),
                        latitude=cleaned.get("latitude"),
                        longitude=cleaned.get("longitude"),
                        amenities=cleaned.get("amenities"),
                        is_rera_registered=cleaned.get("is_rera_registered", False),
                        rera_id=cleaned.get("rera_id"),
                        listing_type=cleaned.get("listing_type"),
                        fingerprint=fingerprint,
                        first_seen_at=datetime.utcnow(),
                        last_seen_at=datetime.utcnow(),
                        raw_data=raw,
                    )
                    session.add(prop)
                    new_count += 1

            except Exception:
                error_count += 1
                traceback.print_exc()

        session.commit()

        # Update scrape log
        scrape_log.status = "completed"
        scrape_log.completed_at = datetime.utcnow()
        scrape_log.new_listings = new_count
        scrape_log.updated_listings = updated_count
        scrape_log.errors_count = error_count
        scrape_log.duration_seconds = (
            datetime.utcnow() - start_time
        ).total_seconds()
        session.commit()

        return {
            "platform": platform_name,
            "status": "completed",
            "total_found": len(raw_listings),
            "new": new_count,
            "updated": updated_count,
            "errors": error_count,
        }

    except Exception as e:
        scrape_log.status = "failed"
        scrape_log.completed_at = datetime.utcnow()
        scrape_log.errors_count = 1
        scrape_log.error_message = str(e)[:2000]
        scrape_log.duration_seconds = (
            datetime.utcnow() - start_time
        ).total_seconds()
        session.commit()
        raise

    finally:
        session.close()


@celery_app.task(name="app.tasks.scrape_tasks.scrape_all_platforms")
def scrape_all_platforms(max_pages: int = 5):
    """Trigger scraping for all registered platforms."""
    results = []
    for platform in Platform:
        try:
            result = run_scraper_task.delay(platform.value, max_pages)
            results.append({"platform": platform.value, "task_id": str(result.id)})
        except Exception as e:
            results.append({"platform": platform.value, "error": str(e)})
    return {"triggered": len(results), "tasks": results}
