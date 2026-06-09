from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Application settings loaded from environment variables.

    pydantic-settings reads each field from env vars automatically — e.g.
    DATABASE_URL from the DATABASE_URL env var.  The .env file is loaded
    by docker-compose (env_file directive), not by pydantic, so there's
    no env_file config here.
    """

    DATABASE_URL: str = (
        "postgresql+asyncpg://hoopmetrics:hoopmetrics_dev@localhost:5432/hoopmetrics"
    )
    REDIS_URL: str = "redis://localhost:6379/0"

    # Connection pool bounds — tuned during load testing (Phase 4)
    DB_POOL_MIN: int = 5
    DB_POOL_MAX: int = 20

    # Cache TTLs in seconds — short because data only changes during ingestion
    CACHE_TTL_SHORT: int = 300
    CACHE_TTL_MEDIUM: int = 600
    CACHE_TTL_LONG: int = 3600

    # nba_api ingestion rate limit (seconds between requests)
    INGEST_REQUEST_DELAY: float = 1.5

    # API pagination defaults
    DEFAULT_PAGE_SIZE: int = 25
    MAX_PAGE_SIZE: int = 100

    model_config = {"env_prefix": ""}


settings = Settings()
