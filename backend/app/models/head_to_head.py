import datetime

from sqlalchemy import Date, ForeignKey, Index, Numeric, SmallInteger, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class HeadToHead(Base):
    """Materialized team-vs-team records per season (~7K rows).

    Stored directional: (LAL vs BOS) and (BOS vs LAL) are two rows. Costs 2x
    storage but makes the matchup endpoint a single PK-style lookup with no
    "which side am I?" branching. Rebuilt from games after each ingestion —
    no extra API calls needed.
    """

    __tablename__ = "head_to_head"
    __table_args__ = (
        UniqueConstraint("team_id", "opponent_id", "season_id"),
        # The unique covers team_id-prefix lookups; opponent_id needs its own
        # index for the reverse direction ("everyone's record AGAINST Boston").
        Index("idx_h2h_opponent", "opponent_id"),
    )

    id: Mapped[int] = mapped_column(primary_key=True)
    team_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    opponent_id: Mapped[int] = mapped_column(ForeignKey("teams.id"))
    season_id: Mapped[int] = mapped_column(ForeignKey("seasons.id"))
    wins: Mapped[int] = mapped_column(SmallInteger)
    losses: Mapped[int] = mapped_column(SmallInteger)
    avg_pts_for: Mapped[float | None] = mapped_column(Numeric(4, 1, asdecimal=False))
    avg_pts_against: Mapped[float | None] = mapped_column(Numeric(4, 1, asdecimal=False))
    last_game_date: Mapped[datetime.date] = mapped_column(Date)
