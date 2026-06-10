"""nba_api wrappers: rate limiting, retry with exponential backoff, plain-dict returns.

Every network call funnels through _call_with_retry so throttling and resilience
live in exactly one place. Functions here are deliberately synchronous — nba_api
is built on `requests`, which blocks. The orchestrator wraps these in
asyncio.to_thread() so the event loop (and its DB writes) stay unblocked.

Returns are list[dict] rather than DataFrames so the rest of the pipeline
doesn't grow a pandas dependency for what is just row iteration.
"""

import logging
import time
from collections.abc import Callable
from typing import Any, cast

from nba_api.stats.endpoints import (
    commonteamroster,
    leaguedashplayerbiostats,
    leaguegamelog,
    leaguestandingsv3,
    playbyplayv3,
)
from nba_api.stats.static import players as static_players
from nba_api.stats.static import teams as static_teams
from requests.exceptions import RequestException

from app.config import settings

logger = logging.getLogger(__name__)

# Module-level timestamp of the last outbound request. Fine as a global:
# ingestion is a single-process CLI, and even from worker threads the GIL
# makes the read-then-write race harmless (worst case: two requests slightly
# closer together than the delay).
_last_request_at: float = 0.0


def _throttle() -> None:
    global _last_request_at
    elapsed = time.monotonic() - _last_request_at
    if elapsed < settings.INGEST_REQUEST_DELAY:
        time.sleep(settings.INGEST_REQUEST_DELAY - elapsed)
    _last_request_at = time.monotonic()


def _call_with_retry(make_request: Callable[[], Any], description: str) -> list[dict[str, Any]]:
    """Run one nba_api request with throttling and exponential backoff.

    Retries on network errors AND on KeyError/ValueError: when stats.nba.com
    throttles you, it often returns an empty/garbage JSON body instead of a
    clean 429, which surfaces as a KeyError deep inside nba_api's parsing.
    """
    last_error: Exception | None = None
    for attempt in range(settings.INGEST_MAX_RETRIES + 1):
        _throttle()
        try:
            frame = make_request().get_data_frames()[0]
            return cast("list[dict[str, Any]]", frame.to_dict("records"))
        except (RequestException, KeyError, ValueError, IndexError) as exc:
            last_error = exc
            backoff = settings.INGEST_REQUEST_DELAY * settings.INGEST_BACKOFF_BASE**attempt
            logger.warning(
                "Fetch failed (%s), attempt %d/%d, backing off %.1fs: %r",
                description,
                attempt + 1,
                settings.INGEST_MAX_RETRIES + 1,
                backoff,
                exc,
            )
            time.sleep(backoff)
    raise RuntimeError(f"Giving up on {description} after retries") from last_error


def fetch_team_game_logs(season: str, season_type: str) -> list[dict[str, Any]]:
    """All team box-score lines for a season — 2 rows per game, one API call."""
    return _call_with_retry(
        lambda: leaguegamelog.LeagueGameLog(
            season=season,
            season_type_all_star=season_type,
            player_or_team_abbreviation="T",
            timeout=settings.INGEST_TIMEOUT_SECONDS,
        ),
        f"team game logs {season} {season_type}",
    )


def fetch_player_game_logs(season: str, season_type: str) -> list[dict[str, Any]]:
    """All player box-score lines for a season (~26K rows) in one API call.

    This is the call that makes 8-season ingestion feasible: the alternative —
    per-game box scores — would cost ~10,000 calls instead of 16.
    """
    return _call_with_retry(
        lambda: leaguegamelog.LeagueGameLog(
            season=season,
            season_type_all_star=season_type,
            player_or_team_abbreviation="P",
            timeout=settings.INGEST_TIMEOUT_SECONDS,
        ),
        f"player game logs {season} {season_type}",
    )


def fetch_player_bio_stats(season: str) -> list[dict[str, Any]]:
    """Height/weight/draft info for every player active in a season."""
    return _call_with_retry(
        lambda: leaguedashplayerbiostats.LeagueDashPlayerBioStats(
            season=season, timeout=settings.INGEST_TIMEOUT_SECONDS
        ),
        f"player bio stats {season}",
    )


def fetch_team_roster(team_id: int, season: str) -> list[dict[str, Any]]:
    """Current roster for one team — source of position and birth date."""
    return _call_with_retry(
        lambda: commonteamroster.CommonTeamRoster(
            team_id=team_id, season=season, timeout=settings.INGEST_TIMEOUT_SECONDS
        ),
        f"roster team={team_id} {season}",
    )


def fetch_standings(season: str) -> list[dict[str, Any]]:
    """League standings — the only endpoint that maps teams to conference/division."""
    return _call_with_retry(
        lambda: leaguestandingsv3.LeagueStandingsV3(
            season=season, timeout=settings.INGEST_TIMEOUT_SECONDS
        ),
        f"standings {season}",
    )


def fetch_play_by_play(game_id: str) -> list[dict[str, Any]]:
    """Every event in one game (~470 rows). V3 — the NBA killed V2 in 2024."""
    return _call_with_retry(
        lambda: playbyplayv3.PlayByPlayV3(
            game_id=game_id, timeout=settings.INGEST_TIMEOUT_SECONDS
        ),
        f"play-by-play game={game_id}",
    )


def get_static_teams() -> list[dict[str, Any]]:
    """Franchise data bundled inside the nba_api package — no network call."""
    return cast("list[dict[str, Any]]", static_teams.get_teams())


def get_static_players() -> list[dict[str, Any]]:
    """All-time player name registry bundled with nba_api — no network call."""
    return cast("list[dict[str, Any]]", static_players.get_players())
