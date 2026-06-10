"""Pure transforms: raw nba_api records → dicts shaped like our model columns.

No I/O here. Every function takes plain dicts and returns plain dicts, which
makes this the most unit-testable module in the pipeline — all the data quirks
(string "Undrafted", NaN floats from pandas, ISO-8601 clocks) are neutralized
here so the orchestrator never sees them.
"""

import datetime
import logging
import math
import re
from typing import Any

logger = logging.getLogger(__name__)

# The 19 box-score stats, as (our_column, api_column) pairs — identical for
# team and player logs.
_STAT_COLUMNS = (
    ("fgm", "FGM"),
    ("fga", "FGA"),
    ("fg_pct", "FG_PCT"),
    ("fg3m", "FG3M"),
    ("fg3a", "FG3A"),
    ("fg3_pct", "FG3_PCT"),
    ("ftm", "FTM"),
    ("fta", "FTA"),
    ("ft_pct", "FT_PCT"),
    ("oreb", "OREB"),
    ("dreb", "DREB"),
    ("reb", "REB"),
    ("ast", "AST"),
    ("stl", "STL"),
    ("blk", "BLK"),
    ("tov", "TOV"),
    ("pf", "PF"),
    ("pts", "PTS"),
    ("plus_minus", "PLUS_MINUS"),
)

_CLOCK_RE = re.compile(r"PT(\d+)M([\d.]+)S")


def season_label(year: int) -> str:
    """2016 → '2016-17'. The NBA's canonical season string."""
    return f"{year}-{(year + 1) % 100:02d}"


def _clean(value: Any) -> Any:
    """pandas represents missing values as float NaN — convert to None so
    NULLs reach the DB instead of NaN blowing up on a SMALLINT column."""
    if value is None or (isinstance(value, float) and math.isnan(value)):
        return None
    return value


def _stat_values(record: dict[str, Any]) -> dict[str, Any]:
    return {ours: _clean(record.get(theirs)) for ours, theirs in _STAT_COLUMNS}


def games_from_team_logs(
    records: list[dict[str, Any]], season_id: int
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """Merge the two per-team rows of each game into (game rows, team stat rows).

    The API gives no home/away column; it's encoded in MATCHUP — "DEN vs. LAL"
    means Denver is home, "DEN @ LAL" means Denver is away.
    """
    by_game: dict[str, list[dict[str, Any]]] = {}
    for rec in records:
        by_game.setdefault(rec["GAME_ID"], []).append(rec)

    games: list[dict[str, Any]] = []
    team_stats: list[dict[str, Any]] = []
    for game_id, rows in by_game.items():
        home = next((r for r in rows if " vs. " in r["MATCHUP"]), None)
        away = next((r for r in rows if " @ " in r["MATCHUP"]), None)
        if home is None or away is None or len(rows) != 2:
            # Data anomaly (it happens with this API) — skip loudly, never guess.
            logger.warning(
                "Skipping game %s: can't resolve home/away from %d rows", game_id, len(rows)
            )
            continue
        games.append(
            {
                "id": game_id,
                "season_id": season_id,
                "home_team_id": home["TEAM_ID"],
                "away_team_id": away["TEAM_ID"],
                "game_date": datetime.date.fromisoformat(home["GAME_DATE"]),
                "home_score": home["PTS"],
                "away_score": away["PTS"],
            }
        )
        for rec in (home, away):
            team_stats.append({"game_id": game_id, "team_id": rec["TEAM_ID"], **_stat_values(rec)})
    return games, team_stats


def player_stats_from_logs(
    records: list[dict[str, Any]], valid_game_ids: set[str]
) -> list[dict[str, Any]]:
    """Player box-score lines. game_date is denormalized here on purpose —
    it feeds the (player_id, game_date DESC) index (see PlayerGameStats).

    Rows for games we skipped (home/away anomalies) are filtered out so we
    never violate the games FK.
    """
    rows: list[dict[str, Any]] = []
    for rec in records:
        if rec["GAME_ID"] not in valid_game_ids:
            continue
        rows.append(
            {
                "game_id": rec["GAME_ID"],
                "player_id": rec["PLAYER_ID"],
                "team_id": rec["TEAM_ID"],
                "game_date": datetime.date.fromisoformat(rec["GAME_DATE"]),
                "minutes": _clean(rec.get("MIN")),
                "started": None,  # league logs carry no starter flag — see LIMITATIONS.md
                **_stat_values(rec),
            }
        )
    return rows


def players_from_logs(
    records: list[dict[str, Any]], static_by_id: dict[int, dict[str, Any]]
) -> list[dict[str, Any]]:
    """Build minimal player rows for everyone who appears in the game logs.

    Names come from nba_api's static registry when possible (it has clean
    first/last splits); otherwise we split the log's display name on the
    first space — imperfect for "Karl-Anthony Towns"-style names, which the
    static registry covers anyway. Bio fields stay NULL until enrichment.
    """
    seen: dict[int, dict[str, Any]] = {}
    for rec in records:
        pid = rec["PLAYER_ID"]
        if pid in seen:
            continue
        static = static_by_id.get(pid)
        display = static["full_name"] if static else rec["PLAYER_NAME"]
        if static:
            first, last = static["first_name"], static["last_name"]
        else:
            first, _, last = rec["PLAYER_NAME"].partition(" ")
        seen[pid] = {
            "id": pid,
            "first_name": first,
            "last_name": last or first,  # single-name players (e.g. Nenê)
            "display_name": display,
            "is_active": bool(static["is_active"]) if static else False,
        }
    return list(seen.values())


def parse_draft_value(value: Any) -> int | None:
    """Draft fields arrive as strings, with 'Undrafted' as a sentinel.

    Real responses observed: '2015', 'Undrafted', '', None, NaN.
    """
    value = _clean(value)
    if value is None:
        return None
    text = str(value).strip()
    return int(text) if text.isdigit() else None


def bio_updates_from_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Per-player bio upsert rows from LeagueDashPlayerBioStats."""
    rows: list[dict[str, Any]] = []
    for rec in records:
        height = _clean(rec.get("PLAYER_HEIGHT_INCHES"))
        weight = parse_draft_value(rec.get("PLAYER_WEIGHT"))  # same str-or-junk parsing
        rows.append(
            {
                "id": rec["PLAYER_ID"],
                "display_name": rec["PLAYER_NAME"],
                "height_inches": int(height) if height is not None else None,
                "weight_lbs": weight,
                "draft_year": parse_draft_value(rec.get("DRAFT_YEAR")),
                "draft_round": parse_draft_value(rec.get("DRAFT_ROUND")),
                "draft_number": parse_draft_value(rec.get("DRAFT_NUMBER")),
            }
        )
    return rows


def roster_updates_from_records(records: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Position + birth date from a team roster response (current players only)."""
    rows: list[dict[str, Any]] = []
    for rec in records:
        birth_raw = _clean(rec.get("BIRTH_DATE"))  # e.g. "MAR 06, 1990"
        birth: datetime.date | None = None
        if birth_raw:
            try:
                birth = datetime.datetime.strptime(str(birth_raw).title(), "%b %d, %Y").date()
            except ValueError:
                logger.warning(
                    "Unparseable birth date %r for player %s", birth_raw, rec.get("PLAYER_ID")
                )
        position = _clean(rec.get("POSITION"))
        rows.append(
            {
                "id": rec["PLAYER_ID"],
                "display_name": rec["PLAYER"],
                "position": str(position)[:5] if position else None,
                "birth_date": birth,
            }
        )
    return rows


def parse_clock(iso_clock: str) -> str:
    """'PT07M30.00S' → '07:30'. V3 reports clocks as ISO-8601 durations."""
    match = _CLOCK_RE.fullmatch(iso_clock or "")
    if not match:
        return "00:00"
    minutes, seconds = int(match.group(1)), int(float(match.group(2)))
    return f"{minutes:02d}:{seconds:02d}"


def pbp_rows_from_v3(
    records: list[dict[str, Any]], game_id: str, known_player_ids: set[int]
) -> list[dict[str, Any]]:
    """Play-by-play events with forward-filled running score.

    The API only populates scoreHome/scoreAway on scoring plays (empty string
    otherwise), so we carry the last seen score forward — that's what makes
    "what was the score with 2:00 left?" answerable with a plain row lookup.

    personId is 0 for team/game-level events, and occasionally references
    non-players (officials in replay events); anything not in our players
    table becomes NULL rather than an FK violation.
    """
    rows: list[dict[str, Any]] = []
    home_score, away_score = 0, 0
    for rec in records:
        if rec.get("scoreHome"):
            home_score = int(rec["scoreHome"])
        if rec.get("scoreAway"):
            away_score = int(rec["scoreAway"])
        person = rec.get("personId") or 0
        team = rec.get("teamId") or 0
        event_type = rec.get("actionType") or rec.get("subType") or "Unknown"
        rows.append(
            {
                "game_id": game_id,
                "event_num": rec["actionNumber"],
                "period": rec["period"],
                "clock": parse_clock(rec.get("clock", "")),
                "event_type": str(event_type)[:50],
                "description": rec.get("description") or None,
                "player_id": person if person in known_player_ids else None,
                "team_id": team or None,
                "home_score": home_score,
                "away_score": away_score,
            }
        )
    return rows
