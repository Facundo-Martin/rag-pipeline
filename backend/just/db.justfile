set working-directory := ".."

default:
    @just --list db

# Generate a new migration script
migrate message:
    uv run alembic revision --autogenerate -m "{{message}}"

# Apply all pending migrations
upgrade:
    uv run alembic upgrade head

# Seed local development data (idempotent). Runs inside the app container so a host Postgres on :5432 cannot shadow the Compose database
seed:
    docker compose -f docker/docker-compose.yml exec -T app python -m src.scripts.seed_db
