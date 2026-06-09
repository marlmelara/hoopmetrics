# HoopMetrics

NBA analytics platform — async FastAPI + PostgreSQL + Redis.

> **Work in progress.** Full README coming in Phase 10.

## Quick start

```bash
# Clone and start the stack
git clone https://github.com/marlmelara/hoopmetrics.git
cd hoopmetrics
cp .env.example .env
make dev
```

## Tech stack

- **Backend:** Python 3.12, FastAPI, async SQLAlchemy 2.x, asyncpg
- **Database:** PostgreSQL 16
- **Cache:** Redis 7
- **Infra:** Docker, AWS ECS Fargate
- **CI/CD:** GitHub Actions
