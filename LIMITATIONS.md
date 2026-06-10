# Limitations — HoopMetrics

Honest accounting of what this project does and doesn't do.
Updated as we build.

---

## Data ingestion (Phase 1)

**No starting-lineup data.** `player_game_stats.started` and
`player_seasons.games_started` are always NULL. The league-wide game log
endpoint (1 API call per season) doesn't carry a starter flag — only per-game
box score endpoints do, and fetching those would cost ~10,000 API calls
instead of 16. Enriching recent seasons from box scores is a known follow-up.

**Minutes are whole numbers.** The league game log reports integer minutes
(e.g. 32), not "32:15". Fine for per-game averages; not fine for
second-precision analysis.

**Play-by-play covers recent seasons only (2022-23 onward).** Each game costs
one API call (~470 events/game). Full 8-season coverage would be ~10K extra
calls (~5 hours throttled) and ~5M rows. The table design supports backfill —
the ingestion is resumable and only fetches games with no events yet.

**Aggregates rebuild via truncate + recompute.** `player_seasons` and
`head_to_head` are torn down and rebuilt after each ingestion run. Correct and
fast at our scale (~6K rows, milliseconds), but it wouldn't survive real-time
updates — incremental recomputation of only changed seasons would be the next
step at production scale.

**The NBA stats API is unofficial.** stats.nba.com is undocumented, throttles
aggressively, and changes shape without notice (it killed the PlayByPlayV2
endpoint entirely in 2024). The pipeline retries with exponential backoff and
treats garbage responses as retryable, but a determined upstream change would
require fetcher updates.

**Season scope: 2016-17 through 2023-24, regular season + playoffs.** No
play-in games, no preseason, no All-Star games. Eight seasons is enough to
demonstrate the schema and query patterns; the pipeline takes `--start-year`/
`--end-year` if more history is wanted.
