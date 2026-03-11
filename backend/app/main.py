"""
FastAPI main application entry point.
"""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
from loguru import logger

from app.config import settings
from app.api import properties, localities, predictions, recommendations, dashboard, scraping, zones, social


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application lifecycle handler."""
    logger.info("Starting Real Estate Price Intelligence Platform...")
    # Initialize database tables on startup
    from app.database import async_engine, Base
    import app.models  # noqa: F401 — ensure all models are registered
    async with async_engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    logger.info("Database tables created/verified.")

    # Seed locality data
    from app.pipeline.seed import async_seed_localities
    await async_seed_localities()

    yield

    logger.info("Shutting down...")
    from app.database import async_engine
    await async_engine.dispose()


app = FastAPI(
    title=settings.APP_NAME,
    version=settings.APP_VERSION,
    description="Scrapes, aggregates, analyzes, and predicts residential property prices in Bangalore",
    lifespan=lifespan,
)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register routers
app.include_router(properties.router, prefix=settings.API_V1_PREFIX, tags=["Properties"])
app.include_router(localities.router, prefix=settings.API_V1_PREFIX, tags=["Localities"])
app.include_router(predictions.router, prefix=settings.API_V1_PREFIX, tags=["Predictions"])
app.include_router(recommendations.router, prefix=settings.API_V1_PREFIX, tags=["Recommendations"])
app.include_router(dashboard.router, prefix=settings.API_V1_PREFIX, tags=["Dashboard"])
app.include_router(scraping.router, prefix=settings.API_V1_PREFIX, tags=["Scraping"])
app.include_router(zones.router, prefix=settings.API_V1_PREFIX, tags=["Zones"])
app.include_router(social.router, prefix=settings.API_V1_PREFIX, tags=["Social Feeds"])


@app.get("/health")
async def health_check():
    return {
        "status": "healthy",
        "version": settings.APP_VERSION,
        "service": settings.APP_NAME,
    }
