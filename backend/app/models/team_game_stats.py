from sqlalchemy import ForeignKey, Index, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.stat_line import StatLineMixin


class TeamGameStats(StatLineMixin, Base):
    """One team's box score line for one game (~20K rows: 2 per game)."""

    __tablename__ = "team_game_stats"
    __table_args__ = (
        # The unique constraint is also the idempotency mechanism: re-running
        # ingestion hits ON CONFLICT DO NOTHING against it.
        # Note: it doubles as an index on game_id (leftmost-prefix rule), so
        # there is deliberately NO separate idx on game_id.
        UniqueConstraint("game_id", "team_id"),
        Index("idx_tgs_team", "team_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[str] = mapped_column(String(10), ForeignKey("games.id"))
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
