"""Materialized aggregate rebuilds: player_seasons and head_to_head.

Hand-written SQL on purpose — these are the interesting analytical queries,
and hiding them behind ORM query-builder calls would bury the logic that
matters. Strategy is truncate + rebuild: at ~5K and ~7K rows it completes in
milliseconds, is trivially correct (no incremental-update edge cases), and
runs only after batch ingestion. LIMITATIONS.md notes why this wouldn't
survive contact with real-time data.
"""

import logging
from typing import Any, cast

from sqlalchemy import CursorResult, text
from sqlalchemy.ext.asyncio import AsyncSession

logger = logging.getLogger(__name__)

# Season shooting percentages are SUM(made)/SUM(attempted), NOT AVG(per-game pct):
# averaging percentages would weigh a 1-for-1 night the same as 10-for-20.
# NULLIF turns zero attempts into NULL instead of a divide-by-zero.
_PLAYER_SEASONS_SQL = """
INSERT INTO player_seasons
    (player_id, season_id, team_id, games_played, games_started,
     mpg, ppg, rpg, apg, spg, bpg, topg, fg_pct, fg3_pct, ft_pct)
SELECT
    pgs.player_id,
    g.season_id,
    pgs.team_id,
    COUNT(*),
    NULL,
    ROUND(AVG(pgs.minutes)::numeric, 1),
    ROUND(AVG(pgs.pts)::numeric, 1),
    ROUND(AVG(pgs.reb)::numeric, 1),
    ROUND(AVG(pgs.ast)::numeric, 1),
    ROUND(AVG(pgs.stl)::numeric, 1),
    ROUND(AVG(pgs.blk)::numeric, 1),
    ROUND(AVG(pgs.tov)::numeric, 1),
    ROUND(SUM(pgs.fgm)::numeric / NULLIF(SUM(pgs.fga), 0), 3),
    ROUND(SUM(pgs.fg3m)::numeric / NULLIF(SUM(pgs.fg3a), 0), 3),
    ROUND(SUM(pgs.ftm)::numeric / NULLIF(SUM(pgs.fta), 0), 3)
FROM player_game_stats pgs
JOIN games g ON g.id = pgs.game_id
GROUP BY pgs.player_id, g.season_id, pgs.team_id
"""

# Each game contributes one row from each side's perspective (UNION ALL),
# then we aggregate per (team, opponent, season). Directional storage means
# the matchup endpoint never has to ask "which side of the row am I?".
_HEAD_TO_HEAD_SQL = """
INSERT INTO head_to_head
    (team_id, opponent_id, season_id, wins, losses,
     avg_pts_for, avg_pts_against, last_game_date)
SELECT
    sides.team_id,
    sides.opponent_id,
    sides.season_id,
    SUM(sides.won),
    COUNT(*) - SUM(sides.won),
    ROUND(AVG(sides.pts_for)::numeric, 1),
    ROUND(AVG(sides.pts_against)::numeric, 1),
    MAX(sides.game_date)
FROM (
    SELECT home_team_id AS team_id, away_team_id AS opponent_id, season_id,
           home_score AS pts_for, away_score AS pts_against,
           (home_score > away_score)::int AS won, game_date
    FROM games
    UNION ALL
    SELECT away_team_id, home_team_id, season_id,
           away_score, home_score,
           (away_score > home_score)::int, game_date
    FROM games
) sides
GROUP BY sides.team_id, sides.opponent_id, sides.season_id
"""


async def rebuild_player_seasons(session: AsyncSession) -> int:
    await session.execute(text("TRUNCATE player_seasons"))
    result = await session.execute(text(_PLAYER_SEASONS_SQL))
    count = cast("CursorResult[Any]", result).rowcount or 0
    logger.info("Rebuilt player_seasons: %d rows", count)
    return count


async def rebuild_head_to_head(session: AsyncSession) -> int:
    await session.execute(text("TRUNCATE head_to_head"))
    result = await session.execute(text(_HEAD_TO_HEAD_SQL))
    count = cast("CursorResult[Any]", result).rowcount or 0
    logger.info("Rebuilt head_to_head: %d rows", count)
    return count
