from sqlalchemy.ext.asyncio import create_async_engine, AsyncSession, async_sessionmaker
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from app.config import settings

_is_sqlite = settings.DATABASE_URL.startswith("sqlite")

# Async engine for FastAPI
_async_kwargs = dict(echo=settings.DEBUG)
if not _is_sqlite:
    _async_kwargs.update(pool_size=20, max_overflow=10, pool_pre_ping=True)

async_engine = create_async_engine(settings.DATABASE_URL, **_async_kwargs)

AsyncSessionLocal = async_sessionmaker(
    bind=async_engine,
    class_=AsyncSession,
    expire_on_commit=False,
)

# Sync engine for Celery workers / Alembic / seed
_sync_kwargs = dict(echo=settings.DEBUG)
if not _is_sqlite:
    _sync_kwargs.update(pool_size=10, max_overflow=5, pool_pre_ping=True)

sync_engine = create_engine(settings.SYNC_DATABASE_URL, **_sync_kwargs)

SyncSessionLocal = sessionmaker(bind=sync_engine)

# Alias expected by seed.py and tasks
sync_session_factory = SyncSessionLocal

# Enable WAL mode and foreign keys for SQLite
if _is_sqlite:
    @event.listens_for(sync_engine, "connect")
    def _set_sqlite_pragma(dbapi_conn, _):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA journal_mode=WAL")
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()


class Base(DeclarativeBase):
    pass


async def get_async_session():
    async with AsyncSessionLocal() as session:
        try:
            yield session
        finally:
            await session.close()


def get_sync_session():
    session = SyncSessionLocal()
    try:
        yield session
    finally:
        session.close()
