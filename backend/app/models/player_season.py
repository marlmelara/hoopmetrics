from sqlalchemy import ForeignKey, Index, Numeric, SmallInteger, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class PlayerSeason(Base):
    """Materialized per-season averages, rebuilt after each ingestion run.

    Application-computed instead of a Postgres MATERIALIZED VIEW because:
    matviews can't have FKs, can't grow custom computed stats without a
    recreate, and an explicit rebuild step in the pipeline is testable.
    The data only changes during batch ingestion, so "rebuild after ingest"
    is exactly as fresh as a matview REFRESH would be.

    The 3-column unique constraint (not just player+season) is for mid-season
    trades: a traded player has a separate stat line per team.
    games_started stays NULL until starter data exists (see LIMITATIONS.md).
    """

    __tablename__ = "player_seasons"
    __table_args__ = (UniqueConstraint("player_id", "season_id", "team_id"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    player_id: Mapped[int] = mapped_column(ForeignKey("players.id"))
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id"))
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    games_played: Mapped[int] = mapped_column(SmallInteger)
    games_started: Mapped[int | None] = mapped_column(SmallInteger)
    mpg: Mapped[float | None] = mapped_column(Numeric(4, 1, asdecimal=False))
    ppg: Mapped[float | None] = mapped_column(Numeric(4, 1, asdecimal=False))
    rpg: Mapped[float | None] = mapped_column(Numeric(4, 1, asdecimal=False))
    apg: Mapped[float | None] = mapped_column(Numeric(4, 1, asdecimal=False))
    spg: Mapped[float | None] = mapped_column(Numeric(4, 1, asdecimal=False))
    bpg: Mapped[float | None] = mapped_column(Numeric(4, 1, asdecimal=False))
    topg: Mapped[float | None] = mapped_column(Numeric(4, 1, asdecimal=False))
    # Season percentages are computed from summed makes/attempts, NOT averaged
    # per-game percentages — a 2-for-2 night and a 5-for-20 night must not
    # weigh equally.
    fg_pct: Mapped[float | None] = mapped_column(Numeric(5, 3, asdecimal=False))
    fg3_pct: Mapped[float | None] = mapped_column(Numeric(5, 3, asdecimal=False))
    ft_pct: Mapped[float | None] = mapped_column(Numeric(5, 3, asdecimal=False))


# One index per leaderboard stat: each serves "top N by X in season Y" with
# zero sort. Declared with .desc() expressions, hence outside __table_args__.
Index("idx_ps_season_ppg", PlayerSeason.season_id, PlayerSeason.ppg.desc())
Index("idx_ps_season_rpg", PlayerSeason.season_id, PlayerSeason.rpg.desc())
Index("idx_ps_season_apg", PlayerSeason.season_id, PlayerSeason.apg.desc())
