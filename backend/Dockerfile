# --- Stage 1: Build dependencies ---
FROM python:3.12-slim AS builder

WORKDIR /build

COPY pyproject.toml .
# Extract dependency list from pyproject.toml and install them without
# building the app itself — keeps this stage source-free for better
# Docker layer caching (deps change less often than source code).
RUN python3 -c "import tomllib; \
    deps = tomllib.load(open('pyproject.toml','rb'))['project']['dependencies']; \
    print('\n'.join(deps))" > /tmp/requirements.txt && \
    pip install --no-cache-dir --prefix=/install -r /tmp/requirements.txt

# --- Stage 2: Runtime image ---
FROM python:3.12-slim

# Non-root user — a basic security practice for containers.
# If the app gets compromised, the attacker can't write to /usr or /etc.
RUN groupadd -r appuser && useradd -r -g appuser -d /app appuser

WORKDIR /app

# Copy only the installed packages from the builder stage,
# keeping the final image small (no build tools, no pip cache).
COPY --from=builder /install /usr/local
COPY . .

# httpx is needed for the docker-compose health check command
RUN pip install --no-cache-dir httpx

USER appuser

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--reload"]
