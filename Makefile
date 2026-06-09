.PHONY: dev down test lint typecheck migrate ingest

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
	cd backend && python -m pytest tests/ -v

# Lint + format check
lint:
	cd backend && python -m ruff check . && python -m ruff format --check .

# Static type checking
typecheck:
	cd backend && python -m mypy app/

# Run Alembic migrations
migrate:
	cd backend && python -m alembic upgrade head

# Run the NBA data ingestion pipeline
ingest:
	cd backend && python -m app.ingestion.ingest
