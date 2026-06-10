import datetime

from sqlalchemy import Boolean, Date, Index, SmallInteger, String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Player(Base):
    """One row per player who appears in our ingested games (~2,500 rows).

    PK is the NBA's player_id — same reasoning as teams.

    Bio fields are nullable because they come from a different endpoint than
    game logs (LeagueDashPlayerBioStats + team rosters), and historical or
    fringe players are often missing data. NULL means "source doesn't say" —
    semantically different from 0, which would claim a fact we don't have.
    Draft fields arrive from the API as the literal string "Undrafted";
    the transformer maps that to NULL.
    """

    __tablename__ = "players"
    __table_args__ = (
        # Name search ("find Curry") and active-roster filters are the two
        # access patterns for this table beyond PK lookups.
        Index("idx_players_last_name", "last_name"),
        Index("idx_players_is_active", "is_active"),
    )

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    first_name: Mapped[str] = mapped_column(String(50))
    last_name: Mapped[str] = mapped_column(String(50))
    display_name: Mapped[str] = mapped_column(String(100))
    position: Mapped[str | None] = mapped_column(String(5))  # G, F, C, G-F
    height_inches: Mapped[int | None] = mapped_column(SmallInteger)
    weight_lbs: Mapped[int | None] = mapped_column(SmallInteger)
    birth_date: Mapped[datetime.date | None] = mapped_column(Date)
    draft_year: Mapped[int | None] = mapped_column(SmallInteger)  # NULL = undrafted
    draft_round: Mapped[int | None] = mapped_column(SmallInteger)
    draft_number: Mapped[int | None] = mapped_column(SmallInteger)
    is_active: Mapped[bool] = mapped_column(Boolean, default=False)
