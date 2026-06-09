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
