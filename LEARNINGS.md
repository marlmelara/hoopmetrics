# Learnings — HoopMetrics

A running log of what I'm learning as Claude Code builds this project.
Filled in at the end of every phase, in my own words.

---

## Phase 0 — Repo skeleton
**Completed:** 2026-06-09

**What I learned (in my own words):**
- I learned what aysnchronous means in the context of software engineering, and how its also important to be using updated commands and functions on whatever platform you're on as they can greatly better your code and thus your software.
- I learned that in a production environment, you want to have a non-root user and a root where the root carries all the builder packages, and the non-root is what the app user is using.
- I learned that it is a design error to have a redis cache error allow the API to go down. It is best practice to let the database do it, even if it takes longer. The cache is there to save us time, but if the drawback is making the API crash, then better to avoid that risk altogether.

**Things I asked Claude Code to re-explain:**
- 

**Things to study deeper later:**
- 

**Recall check:**
- Q: Why does the FastAPI app use a `lifespan` async context manager instead of `@app.on_event("startup")` decorators?
  A: Because lifespan is the new and official replacement for FastAPI, and `app.on_event` was the previous, outdated one. The way the new one works, it has both the startup and shutdown built into the same function, so it will never "forget" or fail once it has been written in, as it comes in a package for us.
  Grade: correct — One small sharpening: it's not that the code *can't fail*; it's that the *developer can't forget* to write the cleanup. Startup code goes before `yield`, shutdown code after it, in the same function — so when you acquire a resource, the place to release it is staring at you. With separate decorators, the shutdown handler is a separate function you might never write.
- Q: In database.py, what's the difference between `pool_size` and `max_overflow`, and why do we set them the way we do?
  A: pool_size sets the amount of active connections allowed at once, and max_overflow is basically a buffer that is added onto that for whenever there is higher than expected traffic during peak rush hours, and that also has a hard cap of allowed temporary buffer of active connections as well.
  Grade: partial — The burst-buffer mental model is right, and you got that the hard cap is pool_size + max_overflow. Two fixes: (1) pool_size isn't the max active at once — it's the number of *persistent* connections the pool keeps open and reuses. Overflow connections are *temporary*: when returned, they're closed instead of going back to the pool. So the real distinction is persistent-and-reused vs. created-on-demand-and-discarded. (2) The "why we set them this way" part: we start conservative (5 base / 20 cap) because we have no load data yet — Phase 4 load testing will tell us the right numbers, and the resume bullet comes from measuring that.
- Q: Why does cache.py silently catch Redis errors instead of letting them crash the request?
  A: Because if we let that happen, it would be a very flawed design error. We cannot allow one error to crash our entire API, so instead if that happens, we log it and then let it pull from the database, albeit slower, to get the request done.
  Grade: correct — That's the heart of it: the cache is an optimization, not the source of truth, so its failure mode must be "slower" not "broken." The one extra nuance worth holding onto for interviews: this is only correct *because* Redis holds derived data here. If Redis held authoritative data (sessions, rate-limit counters), swallowing errors would silently give wrong answers, and you'd want the error to propagate instead.

---

## Phase 1 — Schema + ingestion
**Completed:** 2026-06-10

**What I learned (in my own words):**
- In a production environment, things like limiting the API calls to lower cost matter and sometimes we need to make decisions of omitting certain data in order to achieve that.
- If there is immutable data, we can get away with denormalizting it as we are not losing the integrity of the data and on top of that, we don't have to worry about things like making sure the data is up to date as we can let it be 'stale'.
- I learned how to ingest large amounts of data efficiently as well as making sure to be just as efficient if we want to pass over it again to add missing data. We can 'skip' over rows if we have already ingested them.

**Things I asked Claude Code to re-explain:**
- 

**Things to study deeper later:**
- 

**Recall check:**
- Q: What happens if we run `make ingest` twice in a row? Walk me through the exact mechanism that makes the second run insert zero rows — where does the "skipped" number come from?
  A: If we run 'make ingest' twice in a row, the way we have it set up, it will go through the ingestion process and it will check during insert if its already ingested. If it is, it will silently drop it. That "skipped" number comes from all of the rows that we ingested that we already have. We know that if we ingest it and we have a duplicate, it will count torwards the skip counter and skip over it. It will only ingest new information.
  Grade: partial — The behavior is right, and "check during insert" (not before) is an important detail you got. What's missing is naming the mechanism, which is what an interviewer will push on: it's `INSERT ... ON CONFLICT DO NOTHING`, anchored to each table's UNIQUE constraint — e.g. (game_id, player_id). *Postgres* does the checking by enforcing its own constraint; we never wrote any duplicate-detection code. And the skipped number isn't counted by checking anything: the insert's rowcount reports how many rows were actually written, so skipped = rows submitted − rowcount. "The database enforces its own invariant; we just read the receipt" is the senior-level phrasing.
- Q: We copied game_date onto player_game_stats even though it already lives on games. Why — and what property of this particular data makes the denormalization safe?
  A: We did this to answer a very common question we will be asked. "How did player do on his last x games and what were his y stats." The property of this particular data which makes denormaization safe is because this data is immutable data. We do not have to worry about it going stale. 
  Grade: correct — Both halves right: the hot query, and immutability as the safety property. To make it interview-complete, add the *index* half of the why: with game_date on the stat row, the compound index (player_id, game_date DESC) satisfies the WHERE, the ORDER BY, and the LIMIT in one index walk. Without it, the date lives across a join, and Postgres can't use an index to satisfy an ORDER BY that crosses a join — every "last 25 games" query would fetch then sort. The denormalization exists to feed that index.
- Q: The pipeline gets 216K player stat rows out of just 16 API calls. What was the alternative we rejected, and what two pieces of data did rejecting it cost us?
  A: The alternative was to call the API over 10k+ times in order to achieve the same outcome. The two pieces of data we rejected were the two starting lineup stats and by not including this, we are missing out on starting lineup stats. If we wanted to include it, we would have to pull from the per-game box score endpoints, which would be brutal to do and not cost effective at all.
  Grade: partial — The alternative (per-game box scores, ~10K calls vs 16) and its verdict are right. But the two costs are two *different* things, and you named one twice: (1) the starting-lineup flag — `started` and `games_started` are NULL everywhere; (2) minutes precision — the league log reports whole minutes (32), not "32:15". Worth restating the cost in time too, since that's the number that justifies the decision: at ~1.5s per throttled call, 10K calls is 4+ hours against an API that bans aggressive clients, vs ~1 minute for the 16-call path.

---

---
