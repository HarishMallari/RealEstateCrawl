from pydantic_settings import BaseSettings
from typing import Optional
from pathlib import Path

# Resolve DB path relative to backend/ directory
_backend_dir = Path(__file__).resolve().parent.parent
_db_path = _backend_dir / "realestate.db"


class Settings(BaseSettings):
    # Application
    APP_NAME: str = "Real Estate Price Intelligence Platform"
    APP_VERSION: str = "1.0.0"
    DEBUG: bool = True

    # Database — defaults to SQLite for local development
    DATABASE_URL: str = f"sqlite+aiosqlite:///{_db_path}"
    SYNC_DATABASE_URL: str = f"sqlite:///{_db_path}"

    # Redis (optional — set to empty to disable)
    REDIS_URL: str = ""

    # Celery (optional — disabled when Redis not available)
    CELERY_BROKER_URL: str = ""
    CELERY_RESULT_BACKEND: str = ""

    # Scraping
    SCRAPE_DELAY_MIN: float = 2.0
    SCRAPE_DELAY_MAX: float = 5.0
    MAX_CONCURRENT_SCRAPERS: int = 3
    PROXY_LIST: Optional[str] = None  # comma-separated proxy URLs
    RESPECT_ROBOTS_TXT: bool = True

    # ML
    MODEL_RETRAIN_INTERVAL_HOURS: int = 24
    PREDICTION_HORIZONS_MONTHS: list = [3, 6, 12]

    # API
    API_V1_PREFIX: str = "/api/v1"
    CORS_ORIGINS: list = ["http://localhost:3000", "http://127.0.0.1:3000"]

    class Config:
        env_file = ".env"
        case_sensitive = True


settings = Settings()
