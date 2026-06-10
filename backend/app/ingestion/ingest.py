"""Ingestion orchestrator. Run as a module:

    python -m app.ingestion.ingest                  # core: games + stats + aggregates
    python -m app.ingestion.ingest --pbp-only       # play-by-play backfill (resumable)
    python -m app.ingestion.ingest --aggregates-only

Idempotency model: every bulk insert is INSERT ... ON CONFLICT DO NOTHING
against the table's natural unique constraint, so re-running any scope is
safe — already-present rows are counted as "skipped", never duplicated or
overwritten. Fetches are synchronous (nba_api blocks) and run in a worker
thread via asyncio.to_thread; all DB work stays on the event loop.
"""

import argparse
import asyncio
import datetime
import logging
import time
from collections.abc import Iterator, Sequence
from typing import Any, cast

from sqlalchemy import CursorResult, func, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import settings
from app.database import async_session_factory, engine
from app.ingestion import aggregates, fetchers, transformers
from app.models import (
    Game,
    IngestionLog,
    PlayByPlay,
    Player,
    PlayerGameStats,
    Season,
    Team,
    TeamGameStats,
)

logger = logging.getLogger(__name__)

SEASON_TYPES = ("Regular Season", "Playoffs")


def _utcnow() -> datetime.datetime:
    return datetime.datetime.now(datetime.UTC)


def _chunks(rows: list[dict[str, Any]], size: int) -> Iterator[list[dict[str, Any]]]:
    for i in range(0, len(rows), size):
        yield rows[i : i + size]


async def _bulk_insert(
    session: AsyncSession,
    model: type[Any],
    rows: list[dict[str, Any]],
    conflict_cols: Sequence[str],
) -> tuple[int, int]:
    """Chunked INSERT ... ON CONFLICT DO NOTHING. Returns (inserted, skipped).

    rowcount on an ON CONFLICT DO NOTHING insert is the number of rows
    actually written, which is exactly the idempotency receipt we log.
    """
    inserted = 0
    for chunk in _chunks(rows, settings.INGEST_CHUNK_SIZE):
        stmt = (
            pg_insert(model)
            .values(chunk)
            .on_conflict_do_nothing(index_elements=list(conflict_cols))
        )
        result = await session.execute(stmt)
        # session.execute is typed as the generic Result, but DML statements
        # return a CursorResult at runtime — rowcount lives there.
        inserted += cast("CursorResult[Any]", result).rowcount or 0
    return inserted, len(rows) - inserted


# --- ingestion_log bookkeeping -------------------------------------------------


async def _guard_concurrent_runs(session: AsyncSession) -> None:
    """Refuse to start while another run is live; reap runs that died mid-flight."""
    cutoff = _utcnow() - datetime.timedelta(hours=settings.INGEST_STALE_RUN_HOURS)
    await session.execute(
        update(IngestionLog)
        .where(IngestionLog.status == "running", IngestionLog.started_at < cutoff)
        .values(
            status="failed",
            completed_at=_utcnow(),
            error_message=f"reaped: still 'running' after {settings.INGEST_STALE_RUN_HOURS}h",
        )
    )
    await session.commit()
    live = await session.scalar(
        select(func.count()).select_from(IngestionLog).where(IngestionLog.status == "running")
    )
    if live:
        raise SystemExit("Another ingestion run is in progress (ingestion_log status='running')")


async def _start_log(
    session: AsyncSession, scope: str, year: int | None = None, season_type: str | None = None
) -> IngestionLog:
    row = IngestionLog(
        started_at=_utcnow(),
        status="running",
        scope=scope,
        season_year=year,
        season_type=season_type,
    )
    session.add(row)
    await session.commit()
    return row


async def _finish_log(
    session: AsyncSession,
    row: IngestionLog,
    *,
    fetched: int = 0,
    inserted: int = 0,
    skipped: int = 0,
    error: str | None = None,
) -> None:
    row.completed_at = _utcnow()
    row.status = "failed" if error else "completed"
    row.error_message = error
    row.records_fetched = fetched
    row.records_inserted = inserted
    row.records_skipped = skipped
    row.duration_seconds = round((row.completed_at - row.started_at).total_seconds(), 2)
    await session.commit()


# --- reference data: teams + seasons -------------------------------------------


async def _upsert_teams(session: AsyncSession, standings_season: str) -> None:
    """Static franchise data + conference/division from the standings endpoint
    (the static dataset doesn't carry conference/division)."""
    standings = await asyncio.to_thread(fetchers.fetch_standings, standings_season)
    by_id = {rec["TeamID"]: rec for rec in standings}
    rows = []
    for team in fetchers.get_static_teams():
        st = by_id.get(team["id"])
        if st is None:
            logger.warning("Team %s missing from standings; skipping", team["abbreviation"])
            continue
        rows.append(
            {
                "id": team["id"],
                "abbreviation": team["abbreviation"],
                "name": team["nickname"],
                "city": team["city"],
                "conference": st["Conference"],
                "division": st["Division"],
            }
        )
    inserted, skipped = await _bulk_insert(session, Team, rows, ["id"])
    await session.commit()
    logger.info("Teams: %d inserted, %d already present", inserted, skipped)


async def _upsert_seasons(
    session: AsyncSession, start_year: int, end_year: int
) -> dict[tuple[int, str], int]:
    rows = [
        {"year": year, "season_type": stype, "display_name": transformers.season_label(year)}
        for year in range(start_year, end_year + 1)
        for stype in SEASON_TYPES
    ]
    await _bulk_insert(session, Season, rows, ["year", "season_type"])
    await session.commit()
    result = await session.execute(select(Season.id, Season.year, Season.season_type))
    return {(year, stype): sid for sid, year, stype in result.all()}


# --- core scope: games, team stats, players, player stats ----------------------


async def _ingest_season(
    session: AsyncSession,
    year: int,
    season_type: str,
    season_id: int,
    static_by_id: dict[int, dict[str, Any]],
) -> None:
    label = transformers.season_label(year)
    log_row = await _start_log(session, "core", year, season_type)
    try:
        team_records = await asyncio.to_thread(fetchers.fetch_team_game_logs, label, season_type)
        player_records = await asyncio.to_thread(
            fetchers.fetch_player_game_logs, label, season_type
        )

        games, team_stats = transformers.games_from_team_logs(team_records, season_id)
        valid_ids = {g["id"] for g in games}
        players = transformers.players_from_logs(player_records, static_by_id)
        player_stats = transformers.player_stats_from_logs(player_records, valid_ids)

        # Insert order respects FKs: players & games before the stat rows.
        ins = skp = 0
        for model, rows, conflict in (
            (Player, players, ["id"]),
            (Game, games, ["id"]),
            (TeamGameStats, team_stats, ["game_id", "team_id"]),
            (PlayerGameStats, player_stats, ["game_id", "player_id"]),
        ):
            i, s = await _bulk_insert(session, model, rows, conflict)
            ins, skp = ins + i, skp + s
        await session.commit()
        await _finish_log(
            session,
            log_row,
            fetched=len(team_records) + len(player_records),
            inserted=ins,
            skipped=skp,
        )
        logger.info(
            "%s %s: %d games | %d rows inserted, %d skipped",
            label,
            season_type,
            len(games),
            ins,
            skp,
        )
    except Exception as exc:
        await session.rollback()
        await _finish_log(session, log_row, error=repr(exc))
        raise


async def _enrich_players(session: AsyncSession, start_year: int, end_year: int) -> None:
    """Second pass: bio (height/weight/draft) per season, position/birth date
    from current rosters. Upserts only touch the enrichment columns, so
    re-running never clobbers anything else."""
    for year in range(start_year, end_year + 1):
        label = transformers.season_label(year)
        records = await asyncio.to_thread(fetchers.fetch_player_bio_stats, label)
        rows = transformers.bio_updates_from_records(records)
        for row in rows:
            first, _, last = str(row["display_name"]).partition(" ")
            row["first_name"], row["last_name"] = first, last or first
            row["is_active"] = False
        bio_cols = ("height_inches", "weight_lbs", "draft_year", "draft_round", "draft_number")
        for chunk in _chunks(rows, settings.INGEST_CHUNK_SIZE):
            stmt = pg_insert(Player).values(chunk)
            stmt = stmt.on_conflict_do_update(
                index_elements=["id"],
                set_={col: stmt.excluded[col] for col in bio_cols},
            )
            await session.execute(stmt)
        await session.commit()
        logger.info("Bio enrichment %s: %d players", label, len(rows))

    roster_label = transformers.season_label(end_year)
    team_ids = (await session.scalars(select(Team.id))).all()
    for team_id in team_ids:
        records = await asyncio.to_thread(fetchers.fetch_team_roster, team_id, roster_label)
        rows = transformers.roster_updates_from_records(records)
        for row in rows:
            first, _, last = str(row["display_name"]).partition(" ")
            row["first_name"], row["last_name"] = first, last or first
            row["is_active"] = True  # being on a current roster is what "active" means
        for chunk in _chunks(rows, settings.INGEST_CHUNK_SIZE):
            stmt = pg_insert(Player).values(chunk)
            stmt = stmt.on_conflict_do_update(
                index_elements=["id"],
                set_={
                    "position": stmt.excluded["position"],
                    "birth_date": stmt.excluded["birth_date"],
                    "is_active": stmt.excluded["is_active"],
                },
            )
            await session.execute(stmt)
    await session.commit()
    logger.info("Roster enrichment: %d teams", len(team_ids))


async def _rebuild_aggregates(session: AsyncSession) -> None:
    log_row = await _start_log(session, "aggregates")
    try:
        count = await aggregates.rebuild_player_seasons(session)
        count += await aggregates.rebuild_head_to_head(session)
        await session.commit()
        await _finish_log(session, log_row, inserted=count)
    except Exception as exc:
        await session.rollback()
        await _finish_log(session, log_row, error=repr(exc))
        raise


# --- play-by-play scope ---------------------------------------------------------


async def _ingest_play_by_play(session: AsyncSession, start_year: int, end_year: int) -> None:
    """Resumable: only fetches games with zero PBP rows, so a crashed run
    picks up where it left off instead of re-spending API calls."""
    pending = (
        await session.scalars(
            select(Game.id)
            .join(Season, Season.id == Game.season_id)
            .where(
                Season.year.between(start_year, end_year),
                ~select(PlayByPlay.id).where(PlayByPlay.game_id == Game.id).exists(),
            )
            .order_by(Game.game_date)
        )
    ).all()
    known_players = set((await session.scalars(select(Player.id))).all())
    logger.info("Play-by-play: %d games pending for %d-%d", len(pending), start_year, end_year)

    log_row = await _start_log(session, "play_by_play", start_year)
    fetched = inserted = skipped = 0
    started = time.monotonic()
    try:
        for n, game_id in enumerate(pending, start=1):
            records = await asyncio.to_thread(fetchers.fetch_play_by_play, game_id)
            rows = transformers.pbp_rows_from_v3(records, game_id, known_players)
            i, s = await _bulk_insert(session, PlayByPlay, rows, ["game_id", "event_num"])
            fetched, inserted, skipped = fetched + len(records), inserted + i, skipped + s
            if n % 20 == 0:
                await session.commit()
            if n % 100 == 0:
                rate = n / (time.monotonic() - started)
                eta_min = (len(pending) - n) / rate / 60 if rate else 0
                logger.info(
                    "PBP progress: %d/%d games (%.0f%%), ETA %.0f min",
                    n,
                    len(pending),
                    100 * n / len(pending),
                    eta_min,
                )
        await session.commit()
        await _finish_log(session, log_row, fetched=fetched, inserted=inserted, skipped=skipped)
    except Exception as exc:
        await session.rollback()
        await _finish_log(
            session,
            log_row,
            fetched=fetched,
            inserted=inserted,
            skipped=skipped,
            error=repr(exc),
        )
        raise


# --- entrypoint ------------------------------------------------------------------


async def main() -> None:
    parser = argparse.ArgumentParser(description="HoopMetrics NBA data ingestion")
    parser.add_argument("--start-year", type=int, default=settings.INGEST_START_YEAR)
    parser.add_argument("--end-year", type=int, default=settings.INGEST_END_YEAR)
    parser.add_argument(
        "--pbp-only", action="store_true", help="only backfill play-by-play (resumable)"
    )
    parser.add_argument("--pbp-start-year", type=int, default=settings.PBP_START_YEAR)
    parser.add_argument("--aggregates-only", action="store_true")
    parser.add_argument(
        "--skip-enrichment",
        action="store_true",
        help="skip player bio/roster enrichment (saves ~38 API calls)",
    )
    args = parser.parse_args()

    async with async_session_factory() as session:
        await _guard_concurrent_runs(session)

        if args.aggregates_only:
            await _rebuild_aggregates(session)
            return
        if args.pbp_only:
            await _ingest_play_by_play(session, args.pbp_start_year, args.end_year)
            return

        await _upsert_teams(session, transformers.season_label(args.end_year))
        season_ids = await _upsert_seasons(session, args.start_year, args.end_year)
        static_by_id = {p["id"]: p for p in fetchers.get_static_players()}

        for year in range(args.start_year, args.end_year + 1):
            for season_type in SEASON_TYPES:
                await _ingest_season(
                    session, year, season_type, season_ids[(year, season_type)], static_by_id
                )
        if not args.skip_enrichment:
            await _enrich_players(session, args.start_year, args.end_year)
        await _rebuild_aggregates(session)

        total_games = await session.scalar(text("SELECT count(*) FROM games"))
        logger.info("Core ingestion complete. games=%s", total_games)

    await engine.dispose()


if __name__ == "__main__":
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    asyncio.run(main())
