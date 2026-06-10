from sqlalchemy import String
from sqlalchemy.orm import Mapped, mapped_column

from app.models.base import Base


class Team(Base):
    """One row per NBA franchise (~30 rows).

    The PK is the NBA's own team_id (e.g. 1610612747 for the Lakers) — no
    surrogate key. Every nba_api response references teams by this ID, so a
    surrogate would force a mapping join on every ingest and every query
    for zero benefit.
    """

    __tablename__ = "teams"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=False)
    abbreviation: Mapped[str] = mapped_column(String(3), unique=True)
    name: Mapped[str] = mapped_column(String(50))
    city: Mapped[str] = mapped_column(String(50))
    conference: Mapped[str] = mapped_column(String(4))  # East / West
    division: Mapped[str] = mapped_column(String(20))
