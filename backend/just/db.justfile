set working-directory := ".."

default:
    @just --list db

# Generate a new migration script
migrate message:
    uv run alembic revision --autogenerate -m "{{message}}"

# Apply all pending migrations
upgrade:
    uv run alembic upgrade head
