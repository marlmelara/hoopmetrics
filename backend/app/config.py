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

    # nba_api ingestion rate limit (seconds between requests).
    # stats.nba.com is unofficial and throttles aggressively — 1.5s keeps us
    # under the radar at the cost of slower ingestion.
    INGEST_REQUEST_DELAY: float = 1.5
    INGEST_MAX_RETRIES: int = 3
    INGEST_BACKOFF_BASE: float = 2.0  # retry N sleeps DELAY * BASE**N seconds
    INGEST_TIMEOUT_SECONDS: int = 30
    INGEST_CHUNK_SIZE: int = 1000  # rows per bulk INSERT statement

    # Data scope: 2016 = the 2016-17 season. 8 seasons ≈ 10.2K games.
    INGEST_START_YEAR: int = 2016
    INGEST_END_YEAR: int = 2023
    # Play-by-play is ~470 events AND one API call per game, so it's scoped
    # to recent seasons only (see LIMITATIONS.md).
    PBP_START_YEAR: int = 2022

    # A 'running' ingestion_log row older than this is considered a crashed
    # run and gets marked failed instead of blocking new runs forever.
    INGEST_STALE_RUN_HOURS: int = 6

    # API pagination defaults
    DEFAULT_PAGE_SIZE: int = 25
    MAX_PAGE_SIZE: int = 100

    model_config = {"env_prefix": ""}


settings = Settings()
