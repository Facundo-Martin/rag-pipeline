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

# Start containers only (detached, no docs server)
dev-d:
    docker compose -f docker/docker-compose.yml up -d

# Rebuild the dev image and (re)start containers. Run after changing dependencies or the Dockerfile
rebuild:
    docker compose -f docker/docker-compose.yml up -d --build

# Build the dev image without starting containers
build:
    docker compose -f docker/docker-compose.yml build

# Stop and remove containers and the network (named volumes, i.e. your data and model caches, are kept)
down:
    docker compose -f docker/docker-compose.yml down

# List running containers for this project
ps:
    docker compose -f docker/docker-compose.yml ps

# List all containers for this project (including stopped, exited, or crashed)
ps-all:
    docker compose -f docker/docker-compose.yml ps -a

# Snapshot live CPU and memory usage for this project's containers
stats:
    docker compose -f docker/docker-compose.yml stats --no-stream

# View container logs
logs:
    docker compose -f docker/docker-compose.yml logs -f app

# Terminal UI for containers, logs and stats (lazydocker). Uses the host binary if installed, else runs it via Docker
tui:
    #!/usr/bin/env bash
    set -euo pipefail
    if command -v lazydocker >/dev/null 2>&1; then
        echo "Using host lazydocker ($(command -v lazydocker))..."
        exec lazydocker
    fi
    echo "lazydocker not installed - running the containerized version instead."
    echo "For a native install: brew install lazydocker (or scoop/choco on Windows)."
    docker run --rm -it \
        -v /var/run/docker.sock:/var/run/docker.sock \
        -v "${XDG_CONFIG_HOME:-$HOME/.config}/lazydocker:/.config/jesseduffield/lazydocker" \
        lazyteam/lazydocker

# Build production Docker image locally
build-prod:
    docker build -f docker/Dockerfile -t backend-app:prod .

# Test production image locally with running infrastructure
test-prod:
    @echo "Starting infrastructure in background..."
    docker compose -f docker/docker-compose.yml up -d db-app redis qdrant
    @echo "Running production container..."
    docker run --rm -it --network rag-pipeline_default -p 8000:8000 -e ENVIRONMENT=production -e DATABASE_URL=postgresql+asyncpg://postgres:postgres@db-app:5432/app_db backend-app:prod

# ---------------------------------------------------------------------------
# Diagnostics and cleanup. Start with `doctor`; escalate to reset/nuke only if needed.
# ---------------------------------------------------------------------------

# Diagnose "why is this not working / which instance is running?": projects, containers, port owners, volumes, disk
doctor:
    #!/usr/bin/env bash
    set -uo pipefail
    ports="4200 5432 5433 5434 6333 6334 6379 8000 8001 8080"

    echo "== Compose projects (any directory). More than one 'rag-pipeline' checkout or a legacy 'docker' project means duplicates"
    docker compose ls -a
    echo
    echo "== Containers"
    docker ps -a --format 'table {{{{.Names}}\t{{{{.Label "com.docker.compose.project"}}\t{{{{.Status}}\t{{{{.Ports}}'
    echo
    echo "== Listeners on this stack's ports (com.docker.* = Docker publishing it; anything else is a host process that conflicts or shadows)"
    args=(); for p in $ports; do args+=("-iTCP:$p"); done
    listeners="$(lsof -nP "${args[@]}" -sTCP:LISTEN 2>/dev/null || true)"
    if [ -n "$listeners" ]; then
        echo "$listeners"
    else
        echo "(none)"
    fi
    echo
    echo "== Host docs server (should be at most one, on :8001)"
    pgrep -fl "zensical serve" || echo "(none)"
    echo
    echo "== Volumes (name, compose project)"
    docker volume ls --format '{{{{.Name}}  [{{{{.Label "com.docker.compose.project"}}]'
    anon="$(docker volume ls -qf dangling=true | grep -cE '^[0-9a-f]{64}$' || true)"
    if [ "$anon" -gt 0 ]; then
      echo "-> $anon orphaned anonymous volume(s). Remove them with: docker volume prune"
    fi
    if docker volume ls -q | grep -q '^docker_'; then
      echo "-> Legacy volumes from the old 'docker' project found. Reclaim them with: just docker::clean-legacy"
    fi
    echo
    echo "== Disk usage (Docker Desktop's builder GC keeps ~20 GB of build cache by default)"
    docker system df

# Remove stale or orphaned containers for this project (keeps databases and model caches)
clean-orphans:
    docker compose -f docker/docker-compose.yml down --remove-orphans

# Wipe this stack: remove containers, network AND all volumes (databases, Qdrant, Redis, model caches)
[confirm("This DELETES all local databases, Qdrant collections and downloaded model caches. Continue? [y/N]")]
reset:
    docker compose -f docker/docker-compose.yml down -v --remove-orphans

# Wipe this stack AND its locally built images (keeps other Docker projects and global build cache untouched)
[confirm("This DELETES this project's databases, model caches, and locally built images. Continue? [y/N]")]
reset-images:
    docker compose -f docker/docker-compose.yml down -v --rmi local --remove-orphans

# Delete ALL Docker build cache (next build is cold)
[confirm("This deletes the whole Docker build cache, not just this project's. Continue? [y/N]")]
prune-cache:
    docker builder prune -af

# Full factory reset: reset + remove the dev image + wipe build cache + stop the docs server. Next start is fully cold
[confirm("FULL RESET: deletes data, model caches, the dev image and the GLOBAL Docker build cache. Continue? [y/N]")]
nuke:
    -docker compose -f docker/docker-compose.yml down -v --remove-orphans
    -docker image rm -f rag-pipeline-dev:latest
    -docker builder prune -af
    -lsof -ti TCP:8001 -sTCP:LISTEN | xargs kill

# Remove leftovers of the pre-rename stack (compose project "docker": containers, docker_* volumes, old images)
[confirm("This DELETES the old 'docker' project's volumes (its databases and caches) and images. Continue? [y/N]")]
clean-legacy:
    -docker compose -p docker -f docker/docker-compose.yml down -v --remove-orphans
    -docker image rm docker-app docker-prefect-worker