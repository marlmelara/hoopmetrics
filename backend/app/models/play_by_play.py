from sqlalchemy import ForeignKey, Index, SmallInteger, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PlayByPlay(Base):
    """One in-game event (~470 per game; ~1.2M rows for two seasons).

    Scoped to recent seasons because each game costs one API call (~10K extra
    calls for full history) — see LIMITATIONS.md. Enables clutch-time stats,
    lead-change analysis, and Phase 8 feature ideas.

    player_id/team_id are nullable: many events are team- or game-level
    (timeouts, period starts), and the FK only carries player-level events.
    home_score/away_score are the running score, forward-filled by the
    transformer because the API only sends scores on scoring plays.
    """

    __tablename__ = "play_by_play"
    __table_args__ = (
        # Idempotency + covers "all events for game X" via leftmost prefix.
        UniqueConstraint("game_id", "event_num"),
        Index("idx_pbp_player", "player_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[str] = mapped_column(String(10), ForeignKey("games.id"))
    event_num: Mapped[int] = mapped_column()
    period: Mapped[int] = mapped_column(SmallInteger)
    clock: Mapped[str] = mapped_column(String(10))  # "07:30" remaining in period
    event_type: Mapped[str] = mapped_column(String(50))
    description: Mapped[str | None] = mapped_column(Text)
    player_id: Mapped[int | None] = mapped_column(ForeignKey("players.id"))
    team_id: Mapped[int | None] = mapped_column(ForeignKey("teams.id"))
    home_score: Mapped[int | None] = mapped_column(SmallInteger)
    away_score: Mapped[int | None] = mapped_column(SmallInteger)
