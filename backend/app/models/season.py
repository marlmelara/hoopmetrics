from sqlalchemy import SmallInteger, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Season(Base):
    """One row per (year, season_type) pair — 16 rows for 8 ingested years.

    This gets a surrogate SERIAL PK (unlike teams/players) because its natural
    key is composite (year + season_type), and composite FKs would force every
    referencing table to carry both columns.

    Why a table at all instead of a `season` column on games: "which seasons
    are ingested?" becomes a 16-row scan instead of a 10K-row DISTINCT, and
    player_seasons gets a clean FK target.
    """

    __tablename__ = "seasons"
    __table_args__ = (UniqueConstraint("year", "season_type"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    year: Mapped[int] = mapped_column(SmallInteger)  # 2023 = the 2023-24 season
    season_type: Mapped[str] = mapped_column(String(20))  # 'Regular Season' | 'Playoffs'
    display_name: Mapped[str] = mapped_column(String(10))  # "2023-24"
