# Phase 0 Debrief — Repo Skeleton

## What was built

We created the full project skeleton for HoopMetrics from an empty directory. This includes:
- A git repository linked to the GitHub remote
- A Docker Compose stack with three services (Postgres 16, Redis 7, and a FastAPI backend) that all come up healthy with `make dev`
- The FastAPI application scaffold: app factory with async lifespan management, pydantic-settings for configuration, async SQLAlchemy engine with connection pooling, and a Redis cache client with graceful degradation
- A multi-stage Dockerfile that produces a slim image running as a non-root user
- Alembic configured for async migrations (ready for Phase 1 schema work)
- A CI stub (GitHub Actions) that will run lint + typecheck on PRs

No database tables, no real endpoints (just `/health`), no data — that's all Phase 1.

## The 5 most important concepts to understand

### 1. FastAPI lifespan vs. on_event decorators

**What:** We use an `@asynccontextmanager` called `lifespan` to manage startup/shutdown, instead of the older `@app.on_event("startup")` pattern.

**Why we chose this:** The `on_event` decorators are deprecated in modern FastAPI. The lifespan context manager is the official replacement — it's cleaner because your startup and shutdown code live together (before and after `yield`), which makes it impossible to forget cleanup. If you acquire a connection pool at startup, the shutdown code to dispose it is right there in the same function, not in a separate decorator you might forget to write.

**What we'd do differently:** If this were a simpler app with no resources to manage, we could skip lifespan entirely — FastAPI would just start and stop.

### 2. Async SQLAlchemy + asyncpg connection pooling

**What:** `database.py` creates an async engine backed by asyncpg, with explicit pool sizing (`pool_size` and `max_overflow`).

**Why we chose this:** The connection pool is the bottleneck under load. Every concurrent request needs a DB connection. If the pool is too small (say 5), your 6th concurrent request blocks waiting for a free connection. If it's too large (say 200), you waste memory and might overwhelm Postgres. We start with conservative defaults (5 base, 20 max) and tune during load testing in Phase 4.

**What we'd do differently:** In a serverless environment (like Vercel Functions or AWS Lambda), you'd use an external connection pooler like PgBouncer, because each Lambda invocation creates its own pool — 100 concurrent Lambdas x 20 connections = 2,000 connections, which would kill Postgres.

### 3. Cache graceful degradation

**What:** `cache.py` wraps every Redis call in a try/except that logs warnings but never crashes the request.

**Why we chose this:** Redis is a cache, not the source of truth. If Redis goes down, the correct behavior is to serve from the database (slower, but correct). If we let Redis errors propagate, a Redis outage would take down the entire API — that's a cache turning into a single point of failure, which defeats the purpose.

**What we'd do differently:** If Redis held authoritative data (like a session store or rate limiter), we'd let errors propagate because returning stale or missing data would be wrong.

### 4. Multi-stage Dockerfile with non-root user

**What:** The Dockerfile has two stages: a `builder` that installs Python packages, and a `runtime` that copies only the installed packages plus the source code. The runtime stage creates a non-root `appuser`.

**Why we chose this:** Two wins. First, the builder has pip, compilers, and build tools that we don't need at runtime — multi-stage keeps them out of the final image (smaller, fewer CVEs to scan). Second, running as non-root means if an attacker exploits the app, they can't write to `/usr`, install packages, or access host filesystems mounted with default permissions.

**What we'd do differently:** In development, you might skip multi-stage for faster build times. We accept the slower build because the resume story about production-grade containers matters more.

### 5. Configuration via pydantic-settings

**What:** `config.py` uses `pydantic-settings` to load all configuration from environment variables, with type validation and defaults.

**Why we chose this:** Environment variables are the twelve-factor app standard for configuration. `pydantic-settings` gives us type validation for free — if someone sets `DB_POOL_MAX=banana`, the app fails fast at startup with a clear error instead of crashing later with a confusing type error. Defaults mean the app works locally without any `.env` file.

**What we'd do differently:** For more complex environments (staging, production, preview), you might layer multiple config sources (env vars > secrets manager > defaults). We'll do this when we deploy to AWS in Phase 5.

## Things you might miss on first read

- **The `pool_pre_ping=True` in database.py:** This tells SQLAlchemy to send a lightweight `SELECT 1` before using a pooled connection. Without it, a connection that timed out while sitting idle would cause the first query to fail. The tradeoff: one extra round-trip per borrowed connection. Worth it for reliability.

- **`expire_on_commit=False` in the session factory:** Without this, accessing any model attribute after `session.commit()` would trigger a lazy load — which would fail in an async context because lazy loads are synchronous. This is a common async SQLAlchemy gotcha.

- **`decode_responses=True` in the Redis client:** Redis returns bytes by default. This flag auto-decodes to strings, so we don't need `.decode()` on every cache read. Saves boilerplate and prevents encoding bugs.

- **The Dockerfile extracts dependencies from pyproject.toml at build time** instead of copying source code into the builder. This means dependency layers get cached by Docker — if you only change source code (not dependencies), the rebuild skips the slow pip install step entirely.
