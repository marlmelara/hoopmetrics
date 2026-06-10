from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

# Naming convention so every constraint gets a deterministic name.
# Without this, Postgres auto-generates names like "games_pkey" vs
# "player_game_stats_game_id_fkey" inconsistently, and Alembic
# autogenerate can't reliably match constraints across revisions.
NAMING_CONVENTION = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_N_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class Base(DeclarativeBase):
    """Shared declarative base — every model registers its table here.

    Alembic reads Base.metadata to autogenerate migrations, so all model
    modules must be imported (see models/__init__.py) before autogenerate runs.
    """

    metadata = MetaData(naming_convention=NAMING_CONVENTION)
