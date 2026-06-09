# HoopMetrics — Claude Code Context

## Session protocol

At the start of every session: read `CLAUDE.md`, `STATUS.md`, `LEARNINGS.md`, and the most recent `debriefs/phase_N.md`. Catch up before doing anything else.

At the end of every session: update `STATUS.md` with what's done and what's next. If we paused mid-phase, note exactly where.

One phase per session, ideally. If a phase is small, two is fine. Never three.

## Learning mode

Marlon is in learning mode. He's not typing code (except Phase 8). After every phase, run the **phase pause ritual** — write debrief, update LEARNINGS.md, ask if he has questions, do a recall check, then stop. Never skip the ritual.

## Project overview

NBA analytics platform. Backend-heavy: async FastAPI + PostgreSQL + Redis. Deployed to AWS ECS. Small Next.js dashboard on Vercel for demos. Everything Dockerized.

## Tech stack (locked — don't add libraries without asking)

- **Backend:** Python 3.12, FastAPI, async SQLAlchemy 2.x, asyncpg, pydantic v2
- **Database:** PostgreSQL 16
- **Cache:** Redis 7
- **Frontend:** Next.js 14 (App Router), TypeScript, Tailwind
- **Data source:** `nba_api` Python library
- **Infra:** Docker, docker-compose (local), AWS ECS Fargate + RDS + ElastiCache (prod)
- **CI/CD:** GitHub Actions
- **Load testing:** k6
- **Testing:** pytest + pytest-asyncio + httpx

## Commands

```bash
make dev        # Bring up Postgres + Redis + backend (hot-reload)
make down       # Stop containers (keep data)
make clean      # Stop containers and delete data
make test       # Run pytest
make lint       # Ruff lint + format check
make typecheck  # mypy --strict
make migrate    # Alembic upgrade head
make ingest     # Run NBA data ingestion pipeline
```

## Quality bar

- Type hints everywhere; `mypy --strict`
- `logging` not `print`
- Async everywhere it matters
- No magic numbers — `config.py` with named constants
- Small focused commits with verb-first messages
- No secrets in repo
