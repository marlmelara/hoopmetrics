import datetime

from sqlalchemy import Date, ForeignKey, Index, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Game(Base):
    """One row per game (~10K rows for 8 seasons).

    PK is the NBA's game_id kept as VARCHAR(10), not cast to BIGINT: the
    leading digits are semantic ("002" = regular season, "004" = playoffs)
    and casting would silently drop the leading zeros that carry that
    meaning. At 10K rows the VARCHAR-vs-BIGINT index size difference is
    noise.
    """

    __tablename__ = "games"
    __table_args__ = (
        # Date-range listings ("games last week") and per-team schedules are
        # the main non-PK access patterns. season_id supports per-season scans
        # during aggregate rebuilds.
        Index("idx_games_date", "game_date"),
        Index("idx_games_home_team", "home_team_id"),
        Index("idx_games_away_team", "away_team_id"),
        Index("idx_games_season", "season_id"),
    )

    id: Mapped[str] = mapped_column(String(10), primary_key=True)
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id"))
    home_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    away_team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    game_date: Mapped[datetime.date] = mapped_column(Date)
    home_score: Mapped[int] = mapped_column(SmallInteger)
    away_score: Mapped[int] = mapped_column(SmallInteger)
