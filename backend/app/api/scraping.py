"""
Scraping control API endpoints — trigger scrapes, view status.
"""
from typing import Optional, List
from fastapi import APIRouter, Depends, Query, BackgroundTasks
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, desc

from app.database import get_async_session
from app.models.scrape_log import ScrapeLog
from app.models.property import Platform
from app.api.schemas import ScrapeRequest, ScrapeStatusResponse

router = APIRouter(prefix="/scraping")


@router.post("/trigger")
async def trigger_scrape(
    request: ScrapeRequest,
    background_tasks: BackgroundTasks,
):
    """
    Trigger a scraping run. Runs asynchronously in background.
    Specify platforms or leave empty for all platforms.
    """
    # Import celery tasks
    from app.tasks.scrape_tasks import run_scraper_task

    platforms = request.platforms
    if not platforms:
        platforms = [p.value for p in Platform]

    task_ids = []
    for platform in platforms:
        try:
            Platform(platform)  # Validate
            result = run_scraper_task.delay(platform, request.max_pages)
            task_ids.append({"platform": platform, "task_id": str(result.id)})
        except ValueError:
            continue

    return {
        "message": f"Triggered scraping for {len(task_ids)} platforms",
        "tasks": task_ids,
    }


@router.get("/status", response_model=List[ScrapeStatusResponse])
async def get_scrape_status(
    platform: Optional[str] = None,
    limit: int = Query(20, ge=1, le=100),
    session: AsyncSession = Depends(get_async_session),
):
    """Get recent scraping run statuses."""
    query = select(ScrapeLog).order_by(desc(ScrapeLog.started_at))

    if platform:
        try:
            query = query.where(ScrapeLog.platform == Platform(platform))
        except ValueError:
            pass

    result = await session.execute(query.limit(limit))
    logs = result.scalars().all()

    return [
        ScrapeStatusResponse(
            platform=log.platform.value if log.platform else "unknown",
            status=log.status,
            started_at=log.started_at,
            completed_at=log.completed_at,
            total_listings_found=log.total_listings_found,
            new_listings=log.new_listings,
            updated_listings=log.updated_listings,
            errors_count=log.errors_count,
            duration_seconds=log.duration_seconds,
        )
        for log in logs
    ]


@router.get("/platforms")
async def list_platforms():
    """List all supported scraping platforms."""
    return {
        "platforms": [
            {"name": p.value, "display_name": p.value.replace("_", " ").title()}
            for p in Platform
        ]
    }
