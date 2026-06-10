import datetime

from sqlalchemy import Boolean, Date, ForeignKey, Index, SmallInteger, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base
from app.models.stat_line import StatLineMixin


class PlayerGameStats(StatLineMixin, Base):
    """One player's box score line for one game — the big table (~210K rows).

    game_date is deliberately denormalized from games: the hottest query is
    "player X's last N games, newest first", and with game_date here the
    compound index (player_id, game_date DESC) satisfies WHERE + ORDER BY
    with zero sort step and zero join. Safe because game dates are immutable
    history — there's no update anomaly to defend against.

    `minutes` is a whole number (the league game log reports integer minutes),
    and `started` is nullable because the starting-lineup flag only exists in
    per-game box score endpoints (~10K extra API calls) — documented in
    LIMITATIONS.md as an enrichment opportunity.
    """

    __tablename__ = "player_game_stats"
    __table_args__ = (
        # Idempotency anchor; also serves game_id lookups via leftmost prefix,
        # so no separate game_id index.
        UniqueConstraint("game_id", "player_id"),
        Index("idx_pgs_player_team", "player_id", "team_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    game_id: Mapped[str] = mapped_column(String(10), ForeignKey("games.id"))
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    # Denormalized: which team the player suited up for that night —
    # answerable without joining through rosters (handles mid-season trades).
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    game_date: Mapped[datetime.date] = mapped_column(Date)
    minutes: Mapped[int | None] = mapped_column(SmallInteger)
    started: Mapped[bool | None] = mapped_column(Boolean)


# DESC indexes need column expressions, so they're declared here rather than
# as strings in __table_args__. Same metadata, same migration.
Index(
    "idx_pgs_player_date",
    PlayerGameStats.player_id,
    PlayerGameStats.game_date.desc(),
)
# Scoring-leaderboard scans ("top single-game performances").
Index("idx_pgs_pts_desc", PlayerGameStats.pts.desc())
