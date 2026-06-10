.PHONY: dev down clean test lint typecheck migrate ingest ingest-pbp

# Host-side tooling runs from the backend venv (mirrors what CI installs).
PY := .venv/bin/python

# Bring up the full local stack (Postgres + Redis + backend with hot-reload)
dev:
	docker compose up --build

# Tear down containers but keep the database volume
down:
	docker compose down

# Tear down everything including the database volume
clean:
	docker compose down -v

# Run the test suite against a real Postgres instance
test:
	cd backend && $(PY) -m pytest tests/ -v

# Lint + format check
lint:
	cd backend && $(PY) -m ruff check . && $(PY) -m ruff format --check .

# Static type checking
typecheck:
	cd backend && $(PY) -m mypy app/

# Run Alembic migrations
migrate:
	cd backend && $(PY) -m alembic upgrade head

# Core NBA ingestion: games, team/player stats, enrichment, aggregates
ingest:
	cd backend && $(PY) -m app.ingestion.ingest

# Play-by-play backfill (long-running, resumable — safe to interrupt)
ingest-pbp:
	cd backend && $(PY) -m app.ingestion.ingest --pbp-only
