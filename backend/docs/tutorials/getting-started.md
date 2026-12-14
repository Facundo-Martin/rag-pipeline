# Getting Started

Stand up a local instance of the RAG pipeline backend from a fresh clone. Upon completion, you will have:

- **Containerized FastAPI Service:** Local API at `http://localhost:8000` with Docker Compose.
- **Interactive API Docs:** OpenAPI 3.1 schema (`/openapi.json`) via Scalar and Swagger UI.
- **Local Documentation Site:** Live Zensical server at `http://localhost:8001`.
- **API Client Collection:** Pre-configured Bruno requests at `collections/rag-pipeline/`.
- **Container Log Viewer:** Real-time web UI for all containers via Dozzle at `http://localhost:8080`.
- **Workflow Orchestration:** Local Prefect server (`http://localhost:4200`) and worker for ArXiv ingestion flows.
- **Persistent Storage & Vector Stack:**
    - **Qdrant:** Vector database and web dashboard at `http://localhost:6333/dashboard`.
    - **PostgreSQL:** Relational metadata and Alembic schemas (`localhost:5432` app, `5433` Prefect, `5434` test).
    - **Redis:** Caching and task broker layer at `localhost:6379`.

Along the way, you will learn how to spin up and monitor a multi-container stack, test live API endpoints, verify end-to-end database persistence, and cleanly tear down your environment when you are done.

## Prerequisites

Install the following tools before proceeding:

- **[Docker Desktop](https://www.docker.com/products/docker-desktop/)** (or Docker Engine with Docker Compose v2+)
- **Git**
- **[uv](https://docs.astral.sh/uv/)** (Python package and environment manager)
- **[just](https://just.systems/man/en/)** _(recommended)_ — task runner used throughout this guide
- **At least 15 GB of free disk space** (20 GB recommended).

!!! note "No pre-installed Python required"
    `uv` automatically downloads and manages **Python 3.14** for this project (pinned in `.python-version`). You do not need Python installed on your machine beforehand—and if you already have an older version (including Python 2 or an older Python 3), `uv` leaves it untouched.

### Verify your environment

1. **Confirm the Docker daemon is active:**

    ```bash
    docker info > /dev/null && echo "Docker is running"
    ```

2. **Ensure required host ports are available:**

    ```bash
    lsof -nP -iTCP:4200 -iTCP:5432 -iTCP:5433 -iTCP:5434 -iTCP:6333 -iTCP:6334 -iTCP:6379 -iTCP:8000 -iTCP:8001 -iTCP:8080 -sTCP:LISTEN
    ```

    _(No output means all required ports are free. Stop any process already listening on these ports before continuing.)_

## Installing the Project

### Clone the repository

```bash
git clone https://github.com/Facundo-Martin/rag-pipeline.git
cd rag-pipeline/backend
```

> **Note:** Run all subsequent commands from the `rag-pipeline/backend` directory.

### Install local development dependencies

Install runtime and development dependencies into a local `.venv` for IDE type-checking and local CLI tools:

```bash
uv sync
```

## Running the Local Stack

### Start all services

Build and start all Docker containers in the background, then launch the live-reloading documentation server:

```bash
just docker::dev
```

Once the containers are up, the terminal prints a summary of active service URLs and attaches to the local Zensical docs server (`http://localhost:8001`) in the foreground.

Revision: Add a note that the first builds may take a while (3-5 minutes) due to XYZ

Revision2: Add placeholder here for macOS gif of me running the terminal command

<details>
<summary><strong>Running without <code>just</code> (manual commands)</strong></summary>

1. Start the Docker services in detached mode:

    ```bash
    docker compose -f docker/docker-compose.yml up -d
    ```

2. In a separate terminal, start the documentation server:

    ```bash
    uv run zensical serve -a localhost:8001
    ```

</details>

### Wait for services

On a fresh clone, the first build downloads Python, Docling, and PyTorch dependencies and streams a long BuildKit log that takes several minutes. Subsequent starts reuse cached layers and complete in seconds.

<!-- TODO: Replace with terminal capture once recorded:
![Terminal output showing the local stack running](../assets/images/stack-running.png)
-->

When startup finishes, you should see the ready summary in your terminal:

```text
✓ Stack is running
  Dozzle:    http://localhost:8080
  API:       http://localhost:8000 (Scalar: /scalar)
  Docs:      http://localhost:8001 (live reload)
  Prefect:   http://localhost:4200
  Qdrant:    http://localhost:6333/dashboard
```

Because `just docker::dev` stays in the foreground to serve the local docs, **open a second terminal** (in `rag-pipeline/backend`) for the verification steps below.

## Verifying the Stack

Run these checks from a second terminal to confirm all containers, API contracts, and database connections are healthy.

### Active services reference

Once the stack is running, the following services and host ports are active (ordered by day-to-day priority):

| Service          | Host Endpoint                                                               | Purpose                                                                                                               |
| :--------------- | :-------------------------------------------------------------------------- | :-------------------------------------------------------------------------------------------------------------------- |
| `dozzle`         | [http://localhost:8080](http://localhost:8080)                              | Web viewer for **all** container logs and live stats                                                                  |
| `app`            | [http://localhost:8000](http://localhost:8000)                              | FastAPI backend (`/` redirects to `/scalar`; runs `alembic upgrade head` on boot)                                     |
| `docs`           | [http://localhost:8001](http://localhost:8001)                              | Zensical docs server — a **host process** started at the end of `just docker::dev`, not a container (live-reloads `docs/`) |
| `prefect-server` | [http://localhost:4200](http://localhost:4200)                              | Prefect orchestration UI and API                                                                                      |
| `prefect-worker` | _(Internal)_                                                                | Executes ingestion flows from the `arxiv-pool` work pool                                                              |
| `qdrant`         | `localhost:6333` (HTTP)<br>`localhost:6334` (gRPC)                          | Vector database ([Dashboard](http://localhost:6333/dashboard))                                                        |
| `db-app`         | `localhost:5432`                                                            | Primary application database (`app_db`)                                                                               |
| `db-prefect`     | `localhost:5433`                                                            | Prefect metadata database (`prefect_db`)                                                                              |
| `db-test`        | `localhost:5434`                                                            | Isolated test database (`app_db_test`)                                                                                |
| `redis`          | `localhost:6379`                                                            | Caching and rate limiting                                                                                             |

!!! note "Note on Bruno"
    Note that Bruno is not listed above because it is a standalone desktop/CLI API client rather than a running background service. It reads the pre-configured request files at `collections/rag-pipeline/` directly, as covered in the next section.

### Explore API contracts

FastAPI automatically generates an [OpenAPI 3.1 specification](http://localhost:8000/openapi.json)—a machine-readable contract for every endpoint and schema—alongside a built-in [Swagger UI](http://localhost:8000/docs). This lets you explore routes and send live test requests straight from your browser without writing scripts or setting up an external HTTP client.

However, Swagger UI can feel cramped as an API grows, making nested schemas harder to scan and offering limited client examples. For that reason, we've included **[Scalar](http://localhost:8000/scalar)**, allowing for cleaner navigation, clearer request/response layouts, a more ergonomic test client, and auto-generated code snippets in cURL, Python, JavaScript, and more.

Additionally, we've included a pre-configured [Bruno](https://www.usebruno.com/) collection at `collections/rag-pipeline/` for repeatable API testing outside the browser. Because Bruno stores requests as plain files directly in Git, teammates can share workflows without cloud accounts or paid workspaces. Bruno is optional; for setup and CLI runs, see the [API Tooling Reference](../reference/api-tooling.md).

### Check liveness and readiness

Now that all services are up and the API contracts are reachable, verify that the FastAPI process is actually responding to requests and connected to PostgreSQL. _(If you run these immediately after startup, give `app` a few seconds to finish `alembic upgrade head` and boot `uvicorn`.)_

- **One-shot automated check (recommended):** verifies liveness, readiness, and the OpenAPI schema in a single command, failing loudly on any error:

    ```bash
    just smoke-test
    # Expected last line: Smoke test passed
    ```

- **Interactive check via Scalar (or Bruno):**
  Open **[Scalar](http://localhost:8000/scalar)** (or load `collections/rag-pipeline/` in Bruno) and test the two health endpoints directly:

    1. **Liveness (`GET /api/v1/health`):** Click **Test Request** → **Send** to confirm the API process is up. Expected `200 OK`:

        ```json
        {"status": "healthy"}
        ```

        <!-- TODO: Replace with macOS GIF of testing GET /api/v1/health in Scalar:
        ![Testing GET /api/v1/health in Scalar](../assets/images/scalar-health-check.gif)
        -->

    2. **Readiness (`GET /api/v1/ready`):** Send the request to confirm PostgreSQL connectivity. Expected `200 OK`:

        ```json
        {"status": "ready", "database": "connected"}
        ```

<details>
<summary><strong>Prefer the terminal? (<code>curl</code> fallback)</strong></summary>

**Liveness check** (expected: `{"status":"healthy"}`):

```bash
curl -fsS http://localhost:8000/api/v1/health
```

**Readiness check** (expected: `{"status":"ready","database":"connected"}`):

```bash
curl -fsS http://localhost:8000/api/v1/ready
```

</details>

!!! tip "Blank output or unexpected redirect?"
    If Scalar fails to load or `curl` returns nothing, a `302` redirect, or an HTML `404`, another local process may be bound to port `8000`. Inspect the response headers with `curl -i http://localhost:8000/api/v1/health` and check the port owner with `lsof -nP -iTCP:8000 -sTCP:LISTEN`.

### Test end-to-end persistence

With liveness and readiness passing, validate the full `Request → Service → PostgreSQL` write/read path by seeding sample data or creating a user directly.

- **Option A: Load idempotent sample data (recommended)**
  Populates a demo user (`demo@example.com`) and two sample ingestion records. Safe to run multiple times. The script runs **inside the `app` container**, so the stack must be running:

    ```bash
    just db::seed
    # Expected: user_created:demo@example.com, document_created:2401.00001v1, document_created:2401.00002v1
    # Re-running prints user_exists / document_exists instead
    ```

- **Option B: Create a user via Scalar or Bruno**
  In **[Scalar](http://localhost:8000/scalar)** (or Bruno), open **`POST /api/v1/users`** and send:

    ```json
    {"email": "you@example.com", "password": "Passw0rd123"}
    ```

  Expected response: `201 Created` returning the new user object (re-running with the same email returns `409 Conflict` — use a different email or Option A for idempotent seeding). Copy the returned `id`, then call **`GET /api/v1/users/{id}`** to verify retrieval.

  <details>
  <summary><strong>Prefer the terminal? (<code>curl</code> fallback)</strong></summary>

  Create a user:

  ```bash
  curl -fsS -X POST http://localhost:8000/api/v1/users \
    -H 'Content-Type: application/json' \
    -d '{"email": "you@example.com", "password": "Passw0rd123"}'
  ```

  Verify retrieval (replace `<id>` with the returned `id`):

  ```bash
  curl -fsS http://localhost:8000/api/v1/users/<id>
  ```

  </details>

## Stopping the Stack

### Inspect resource usage

The local stack runs nine containers simultaneously. Even when idle, they reserve meaningful RAM and CPU, while their images, volumes, and cached models occupy several gigabytes of disk space.

Check live CPU and memory usage for this project's containers:

```bash
just docker::stats
```

<details>
<summary><strong>Running without <code>just</code> (manual command)</strong></summary>

```bash
docker compose -f docker/docker-compose.yml stats --no-stream
```

</details>

Check total Docker disk consumption across images, volumes, and build cache:

```bash
docker system df
```

Shutting the stack down when you are done developing frees RAM and battery immediately without losing your database state or cached models.

### Stop the stack

Unlike typical single-process dev servers (such as running `pnpm dev` or `uvicorn` directly on your machine), pressing `Ctrl+C` here does **not** shut down the backend. Because `just docker::dev` starts the containers in the background (detached mode) and only attaches the docs server to your terminal, you need to stop the docs and spin down the containers separately:

- **Stop the local docs server only:** Press `Ctrl+C` in the terminal running `just docker::dev` (or `zensical`). This stops the host docs server **only** — all Docker containers continue running in the background.
- **Spin down all Docker containers (preserving databases and cached models):**

    ```bash
    just docker::down
    ```

    This spins down the disposable container processes—immediately freeing RAM and CPU—while keeping your persistent Docker volumes (databases, vector collections, and cached models) intact for fast restarts. It does not stop the host docs server if `just docker::dev` is still open in another terminal.

    <details>
    <summary><strong>Running without <code>just</code> (manual command)</strong></summary>

    ```bash
    docker compose -f docker/docker-compose.yml down
    ```

    </details>

### Verify nothing is still running

Confirm that no project containers remain active:

```bash
just docker::ps
# Expected: empty list (no running services)
```

<details>
<summary><strong>Running without <code>just</code> (manual command)</strong></summary>

```bash
docker compose -f docker/docker-compose.yml ps
```

</details>

Confirm that the host docs server has released port `8001`:

```bash
lsof -nP -iTCP:8001 -sTCP:LISTEN
# Expected: no output
```

### Reset project state and cache

Before wiping anything, run the built-in diagnostic check to confirm whether stale containers, port conflicts, or corrupted volumes are actually the cause:

```bash
just docker::doctor
```

_This inspects Compose projects, stopped or crashed containers, port listeners, host docs processes, `rag-pipeline` volumes, and Docker disk usage._

<details>
<summary><strong>Running diagnostics without <code>just</code> (manual commands)</strong></summary>

Check for stopped, crashed, or orphaned containers:

```bash
docker compose -f docker/docker-compose.yml ps -a
```

Inspect volumes owned by this project:

```bash
docker volume ls --filter label=com.docker.compose.project=rag-pipeline
```

Inspect recent error logs if a service failed to boot cleanly:

```bash
docker compose -f docker/docker-compose.yml logs --tail=50
```

</details>

If leftover containers, corrupted database state, or stale volumes from an earlier session are causing issues, reset **only this project's resources** so other Docker projects on your machine remain untouched:

- **Remove stale or orphaned containers from this project (keeps databases and model caches):**

    ```bash
    just docker::clean-orphans
    ```

- **Full project data reset (deletes this project's containers, networks, and volumes):**

    ```bash
    just docker::reset
    ```

- **Full project reset including locally built images (forces a clean rebuild next time):**

    ```bash
    just docker::reset-images
    ```

<details>
<summary><strong>Running resets without <code>just</code> (manual commands)</strong></summary>

Remove orphaned containers only:

```bash
docker compose -f docker/docker-compose.yml down --remove-orphans
```

Full project data reset (containers, networks, and volumes):

```bash
docker compose -f docker/docker-compose.yml down -v --remove-orphans
```

Full project reset including locally built images:

```bash
docker compose -f docker/docker-compose.yml down -v --rmi local --remove-orphans
```

</details>

!!! warning "Destructive project reset & host safety"
    - Running `just docker::reset`, `just docker::reset-images`, or `down -v` permanently deletes this project's PostgreSQL databases, Qdrant collections, and cached Docling/Hugging Face model weights. Your next startup will re-download several gigabytes of models.
    - **Avoid global prune commands** (such as `docker system prune -a --volumes`, `just docker::prune-cache`, or `just docker::nuke`) if you work on other Docker projects on the same machine — those also clear the global Docker build cache across all projects. Stick to the project-scoped commands above unless you intentionally want a full Docker-wide wipe.


## Next Steps

Now that you have stood up, verified, and cleanly torn down the local stack, walk through the remaining tutorials—[Running Scripts](running-scripts.md), [Build Your First Endpoint](first-endpoint.md), [Write and Run Your First Test](first-test.md), and [Indexing Pipeline Walkthrough](indexing-pipeline.md)—before modifying code. Following them in order will get you comfortable with the API workflows, test runner, and ingestion pipeline.

If you prefer to jump straight into the codebase or system design:

- **Understand the system:** Read [Backend Architecture](../concepts/backend/architecture.md) to see how FastAPI, Prefect, PostgreSQL, and Qdrant interact.
- **Build a feature:** Follow [Develop a New Feature](../guides/day-to-day/develop-feature.md) for the end-to-end development workflow.

## External References

- [uv Documentation](https://docs.astral.sh/uv/)
- [just Manual](https://just.systems/man/en/)
- [Docker Compose Reference](https://docs.docker.com/compose/)
- [FastAPI Documentation](https://fastapi.tiangolo.com/)
- [Zensical Documentation](https://zensical.org/docs/)