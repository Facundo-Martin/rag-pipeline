set working-directory := ".."
export COMPOSE_BAKE := "true"

default:
    @just --list docker

# Start containers (detached), print a colorful service summary, and serve docs in the foreground on :8001.
# An already-running docs server on :8001 is reused (not killed, not an error).
dev:
    #!/usr/bin/env bash
    set -euo pipefail
    docs_running=false
    if listener_pid=$(lsof -ti TCP:8001 -sTCP:LISTEN | head -1); [ -n "$listener_pid" ]; then
        if ps -p "$listener_pid" -o command= | grep -q zensical; then
            docs_running=true
        else
            printf '%s\n' "{{RED}}{{BOLD}}✗ Port 8001 is held by a process that is NOT a docs server:{{NORMAL}}"
            lsof -nP -iTCP:8001 -sTCP:LISTEN | tail -n +2
            printf '%s\n' "Stop it (or run {{CYAN}}just docs::serve-force{{NORMAL}}) and re-run."
            exit 1
        fi
    fi

    printf '%s\n' "{{CYAN}}{{BOLD}}▶ Starting Docker stack...{{NORMAL}}"
    if ! docker compose -f docker/docker-compose.yml up -d; then
        printf '%s\n' "{{RED}}{{BOLD}}✗ Containers failed to start.{{NORMAL}}"
        exit 1
    fi

    printf '\n%s\n' "{{GREEN}}{{BOLD}}✓ Stack is running{{NORMAL}}"
    printf '  {{BOLD}}%-10s{{NORMAL}} %s\n' "Dozzle:"  "{{CYAN}}http://localhost:8080{{NORMAL}}"
    printf '  {{BOLD}}%-10s{{NORMAL}} %s\n' "API:"     "{{CYAN}}http://localhost:8000{{NORMAL}} (Scalar: /scalar)"
    printf '  {{BOLD}}%-10s{{NORMAL}} %s\n' "Docs:"    "{{CYAN}}http://localhost:8001{{NORMAL}} (live reload)"
    printf '  {{BOLD}}%-10s{{NORMAL}} %s\n' "Prefect:" "{{CYAN}}http://localhost:4200{{NORMAL}}"
    printf '  {{BOLD}}%-10s{{NORMAL}} %s\n\n' "Qdrant:"  "{{CYAN}}http://localhost:6333/dashboard{{NORMAL}}"

    if [ "$docs_running" = true ]; then
        printf '%s\n' "{{GREEN}}{{BOLD}}✓ Docs already serving:{{NORMAL}} {{CYAN}}http://localhost:8001{{NORMAL}} (reusing existing server)"
    else
        printf '%s\n' "{{YELLOW}}Serving docs in foreground (Ctrl+C to stop docs; containers keep running)...{{NORMAL}}"
        exec uv run zensical serve -a localhost:8001
    fi

# Start containers in background (detached)
dev-d:
    docker compose -f docker/docker-compose.yml up -d

# Stop all running containers
down:
    docker compose -f docker/docker-compose.yml down

# List running containers for this project
ps:
    docker compose -f docker/docker-compose.yml ps

# Snapshot live CPU and memory usage for this project's containers
stats:
    docker compose -f docker/docker-compose.yml stats --no-stream

# Rebuild dev containers from scratch
build:
    docker compose -f docker/docker-compose.yml up --build

# Build production Docker image locally
build-prod:
    docker build -f docker/Dockerfile -t backend-app:prod .

# Test production image locally with running infrastructure
test-prod:
    @echo "Starting infrastructure in background..."
    docker compose -f docker/docker-compose.yml up -d db redis qdrant
    @echo "Running production container..."
    docker run --rm -it --network docker_default -p 8000:8000 -e ENVIRONMENT=production -e DATABASE_URL=postgresql+asyncpg://postgres:postgres@db:5432/app_db backend-app:prod

# View container logs
logs:
    docker compose -f docker/docker-compose.yml logs -f app
