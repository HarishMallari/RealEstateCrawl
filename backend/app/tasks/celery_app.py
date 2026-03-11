"""
Celery application configuration.
"""
from celery import Celery
from celery.schedules import crontab
from app.config import settings

celery_app = Celery(
    "real_estate_crawler",
    broker=settings.CELERY_BROKER_URL,
    backend=settings.CELERY_RESULT_BACKEND,
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="Asia/Kolkata",
    enable_utc=True,
    task_track_started=True,
    task_acks_late=True,
    worker_prefetch_multiplier=1,
    task_soft_time_limit=1800,   # 30 min
    task_time_limit=3600,        # 60 min hard limit
)

# Auto-discover tasks
celery_app.autodiscover_tasks(["app.tasks"])

# Beat schedule — periodic tasks
celery_app.conf.beat_schedule = {
    # Scrape all platforms every 6 hours
    "scrape-all-platforms": {
        "task": "app.tasks.scrape_tasks.scrape_all_platforms",
        "schedule": crontab(minute=0, hour="*/6"),
        "args": (),
    },
    # Compute locality stats daily at 2 AM
    "compute-locality-stats": {
        "task": "app.tasks.analytics_tasks.compute_all_locality_stats",
        "schedule": crontab(minute=0, hour=2),
    },
    # Retrain ML model weekly on Sundays at 3 AM
    "retrain-ml-model": {
        "task": "app.tasks.analytics_tasks.retrain_price_model",
        "schedule": crontab(minute=0, hour=3, day_of_week=0),
    },
    # Compute Buy Scores daily at 4 AM
    "compute-buy-scores": {
        "task": "app.tasks.analytics_tasks.batch_compute_buy_scores",
        "schedule": crontab(minute=0, hour=4),
    },
    # Generate alerts daily at 5 AM
    "generate-alerts": {
        "task": "app.tasks.analytics_tasks.generate_market_alerts",
        "schedule": crontab(minute=0, hour=5),
    },
    # Deduplicate newly scraped properties every 6 hours (offset from scraping)
    "deduplicate-properties": {
        "task": "app.tasks.analytics_tasks.deduplicate_new_properties",
        "schedule": crontab(minute=30, hour="*/6"),
    },
}
