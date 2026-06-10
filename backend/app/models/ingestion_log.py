import datetime

from sqlalchemy import DateTime, Index, Integer, Numeric, SmallInteger, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class IngestionLog(Base):
    """One row per ingestion run per (season, type) — operational telemetry.

    Answers "when was data last refreshed?" and "did anything fail?" without
    grepping logs. Also acts as a concurrency guard: the orchestrator refuses
    to start while a row with status='running' exists.

    TIMESTAMPTZ (timezone=True) everywhere — naive timestamps in a table
    that exists to answer "when?" would be self-sabotage.
    """

    __tablename__ = "ingestion_log"
    __table_args__ = (
        Index("idx_il_status", "status"),
        Index("idx_il_season", "season_year"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    started_at: Mapped[datetime.datetime] = mapped_column(DateTime(timezone=True))
    completed_at: Mapped[datetime.datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(String(20))  # running | completed | failed
    scope: Mapped[str] = mapped_column(String(30))  # core | play_by_play | aggregates
    season_year: Mapped[int | None] = mapped_column(SmallInteger)
    season_type: Mapped[str | None] = mapped_column(String(20))
    records_fetched: Mapped[int] = mapped_column(Integer, default=0)
    records_inserted: Mapped[int] = mapped_column(Integer, default=0)
    records_skipped: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[str | None] = mapped_column(Text)
    duration_seconds: Mapped[float | None] = mapped_column(Numeric(8, 2, asdecimal=False))
