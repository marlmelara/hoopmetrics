from sqlalchemy import Numeric, SmallInteger
from sqlalchemy.orm import Mapped, mapped_column


class StatLineMixin:
    """The 19 box-score stat columns shared by team and player game stats.

    A mixin (not a base class with its own table) because team_game_stats and
    player_game_stats are separate tables that happen to share column shape —
    SQLAlchemy copies these mapped_column definitions into each subclass table.

    All columns are nullable: nba_api occasionally returns missing values
    (e.g. plus_minus on some rows). Storing NULL preserves the truth;
    coercing to 0 would silently corrupt averages.

    SMALLINT (2 bytes) because basketball counting stats max out in the low
    hundreds. Percentages use NUMERIC(5,3) — exact decimal like 0.485, never
    float rounding artifacts. asdecimal=False returns Python floats, which
    serialize cleanly to JSON (we never do arithmetic on them in Python).
    """

    fgm: Mapped[int | None] = mapped_column(SmallInteger)
    fga: Mapped[int | None] = mapped_column(SmallInteger)
    fg_pct: Mapped[float | None] = mapped_column(Numeric(5, 3, asdecimal=False))
    fg3m: Mapped[int | None] = mapped_column(SmallInteger)
    fg3a: Mapped[int | None] = mapped_column(SmallInteger)
    fg3_pct: Mapped[float | None] = mapped_column(Numeric(5, 3, asdecimal=False))
    ftm: Mapped[int | None] = mapped_column(SmallInteger)
    fta: Mapped[int | None] = mapped_column(SmallInteger)
    ft_pct: Mapped[float | None] = mapped_column(Numeric(5, 3, asdecimal=False))
    oreb: Mapped[int | None] = mapped_column(SmallInteger)
    dreb: Mapped[int | None] = mapped_column(SmallInteger)
    reb: Mapped[int | None] = mapped_column(SmallInteger)
    ast: Mapped[int | None] = mapped_column(SmallInteger)
    stl: Mapped[int | None] = mapped_column(SmallInteger)
    blk: Mapped[int | None] = mapped_column(SmallInteger)
    tov: Mapped[int | None] = mapped_column(SmallInteger)
    pf: Mapped[int | None] = mapped_column(SmallInteger)
    pts: Mapped[int | None] = mapped_column(SmallInteger)
    plus_minus: Mapped[int | None] = mapped_column(SmallInteger)
