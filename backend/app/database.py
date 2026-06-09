from collections.abc import AsyncGenerator

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.config import settings

# create_async_engine uses asyncpg under the hood (the driver in the URL).
# pool_size and max_overflow together cap the max simultaneous DB connections
# at pool_size + max_overflow.  These are tuning knobs for Phase 4 load testing.
engine = create_async_engine(
    settings.DATABASE_URL,
    pool_size=settings.DB_POOL_MIN,
    max_overflow=settings.DB_POOL_MAX - settings.DB_POOL_MIN,
    pool_pre_ping=True,
)

async_session_factory = async_sessionmaker(engine, expire_on_commit=False)


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    """FastAPI dependency that yields an async DB session and cleans up after."""
    async with async_session_factory() as session:
        yield session
