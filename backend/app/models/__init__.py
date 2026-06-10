"""All models must be imported here: Alembic autogenerate and create_all only
see tables whose model modules have actually been imported (importing a model
module is what registers its table on Base.metadata)."""

from app.models.base import Base
from app.models.game import Game
from app.models.head_to_head import HeadToHead
from app.models.ingestion_log import IngestionLog
from app.models.play_by_play import PlayByPlay
from app.models.player import Player
from app.models.player_game_stats import PlayerGameStats
from app.models.player_season import PlayerSeason
from app.models.season import Season
from app.models.team import Team
from app.models.team_game_stats import TeamGameStats

__all__ = [
    "Base",
    "Game",
    "HeadToHead",
    "IngestionLog",
    "PlayByPlay",
    "Player",
    "PlayerGameStats",
    "PlayerSeason",
    "Season",
    "Team",
    "TeamGameStats",
]
