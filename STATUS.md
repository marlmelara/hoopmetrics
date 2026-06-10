# Status — HoopMetrics

## Current phase: Phase 1 — COMPLETE (ritual done; recall: partial / correct / partial)

Play-by-play backfill resumed after a killed process (detached via nohup,
~1,900 games remaining as of 2026-06-10 16:28; check with
`SELECT count(DISTINCT game_id) FROM play_by_play` — target 2,626).
If interrupted again: mark the stale 'running' ingestion_log row failed,
then `make ingest-pbp`.

## What's done (Phase 1)
- 10 SQLAlchemy 2.0 models + shared stat-line mixin; mypy --strict clean
- Alembic migration applied: 10 tables, 34 indexes (DESC compound indexes verified in pg)
- Ingestion pipeline: fetchers (rate-limit + backoff) / transformers (pure) / orchestrator
- **Ingested: 10,183 games, 20,366 team stat lines, 216,219 player stat lines, 8 seasons**
- Player enrichment: bio (height/weight/draft) + rosters (position/birth/active)
- Aggregates: 6,708 player_seasons, 7,190 head_to_head (hand-written SQL, truncate+rebuild)
- Idempotency proven: re-run inserted 0 rows, skipped 32,808
- ingestion_log telemetry + stale-run reaper
- 12 transformer unit tests; lint/format/typecheck green
- LIMITATIONS.md updated (no starter flag, integer minutes, PBP scope, unofficial API)
- Data spot-checked against reality: COVID season game counts, 2023-24 PPG leaders exact

## In flight
- PBP backfill for 2022-23 + 2023-24 (detached; ~50 min remaining as of 16:28)

## What's next
- **Phase 2: API surface** (fresh session per one-phase-per-session protocol) —
  12 REST endpoints, pydantic response models, services layer, /docs with real data.
  Endpoint list + cache plan already approved in the planning doc.

## Recall results
- Phase 0: correct / partial (pool sizing — persistent vs temporary connections) / correct
- Phase 1: partial (idempotency — name the mechanism: ON CONFLICT + unique constraint + rowcount)
  / correct (denormalization) / partial (API budget — second cost was minutes precision)
- Recurring theme to coach: answers describe *behavior* well but skip *mechanism names*;
  interviewers probe for the named mechanism.

## Blocked on
- Nothing
