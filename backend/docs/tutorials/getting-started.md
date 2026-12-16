# Getting Started

Stand up a local instance of the RAG pipeline backend from a fresh clone. Upon completion, you will have:

- **Containerized API** built with FastAPI ✅
- **Interactive API docs** in Scalar ✅
- **Local documentation site** on Zensical ✅
- **Pre-configured API collection** for Bruno ✅
- **Real-time container logs** in Dozzle ✅
- **Workflow orchestration** with Prefect ✅
- **Containerized persistent storage & vector stack** (PostgreSQL, Qdrant, Redis) ✅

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

!!! note "First build takes 3–5 minutes"
    On a fresh clone, Docker downloads the Python 3.14 base image alongside Docling and PyTorch dependencies, streaming a long BuildKit log that typically takes **3–5 minutes**. Subsequent starts reuse cached layers and complete in seconds.

<!-- TODO: Replace with macOS GIF of running `just docker::dev` in the terminal:
![Running just docker::dev in the terminal](../assets/images/start-services.gif)
-->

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

As the build finishes, Docker Compose boots each container in dependency order and prints the ready summary in your terminal:

<!-- TODO: Replace with terminal capture once recorded:
![Terminal output showing the local stack running](../assets/images/stack-running.png)
-->

```text
✓ Stack is running
  Dozzle:    http://localhost:8080
  API:       http://localhost:8000 (Scalar: /scalar)
  Docs:      http://localhost:8001 (live reload)
  Prefect:   http://localhost:4200
  Qdrant:    http://localhost:6333/dashboard
```

## Verifying the Stack

Run these checks to confirm all containers, API contracts, and database connections are healthy.

### Active services reference

Once the stack is running, the following services and host ports are active (ordered by day-to-day priority):

| Service          | Host Endpoint                                                               | Purpose                                                                                                               |
| :--------------- | :-------------------------------------------------------------------------- | :-------------------------------------------------------------------------------------------------------------------- |
| `dozzle`         | [http://localhost:8080](http://localhost:8080)                              | Web viewer for **all** container logs and live stats                                                                  |
| `app`            | [http://localhost:8000](http://localhost:8000)                              | FastAPI backend (`/` redirects to `/scalar`; runs `alembic upgrade head` on boot)                                     |
| `docs`           | [http://localhost:8001](http://localhost:8001)                              | Zensical docs server — a **host process**, not a container (live-reloads `docs/`)                                     |
| `prefect-server` | [http://localhost:4200](http://localhost:4200)                              | Prefect orchestration UI and API                                                                                      |
| `prefect-worker` | _(Internal)_                                                                | Executes ingestion flows from the `arxiv-pool` work pool                                                              |
| `qdrant`         | `localhost:6333` (HTTP)<br>`localhost:6334` (gRPC)                          | Vector database ([Dashboard](http://localhost:6333/dashboard))                                                        |
| `db-app`         | `localhost:5432`                                                            | Primary application database (`app_db`)                                                                               |
| `db-prefect`     | `localhost:5433`                                                            | Prefect metadata database (`prefect_db`)                                                                              |
| `db-test`        | `localhost:5434`                                                            | Isolated test database (`app_db_test`)                                                                                |
| `redis`          | `localhost:6379`                                                            | Caching and rate limiting                                                                                             |

!!! note "Note on Bruno"
    Note that Bruno is not listed above because it is a standalone desktop/CLI API client rather than a running background service. It reads the pre-configured request files at `collections/rag-pipeline/` directly, as covered in the next section.

### Inspect containers in Dozzle

Before hitting any API endpoints, open **[Dozzle](http://localhost:8080)** to get a live, browser-based overview of all nine containers without juggling multiple `docker logs` terminals.

In the sidebar, confirm every `rag-pipeline-*` container is running and healthy, and check live CPU/memory metrics at a glance. Click **`rag-pipeline-app-1`** to confirm that `alembic upgrade head` completed cleanly and `uvicorn` is listening on port `8000`.

<!-- TODO: Optional — replace with screenshot of Dozzle showing all running containers:
![Dozzle dashboard showing all running rag-pipeline containers](../assets/images/dozzle-overview.png)
-->

Keep Dozzle open in a tab as you run the checks below—because the dev API runs with `DEBUG=true`, every incoming request and generated SQL query streams there in real time.

### Explore API contracts

FastAPI automatically generates an [OpenAPI 3.1 specification](http://localhost:8000/openapi.json)—a machine-readable contract for every endpoint and schema—alongside a built-in [Swagger UI](http://localhost:8000/docs). This lets you explore routes and send live test requests straight from your browser without writing scripts or setting up an external HTTP client.

However, Swagger UI can feel cramped as an API grows, making nested schemas harder to scan and offering limited client examples. For that reason, we've included **[Scalar](http://localhost:8000/scalar)**, allowing for cleaner navigation, clearer request/response layouts, a more ergonomic test client, and auto-generated code snippets in cURL, Python, JavaScript, and more.

Additionally, we've included a pre-configured [Bruno](https://www.usebruno.com/) collection at `collections/rag-pipeline/` for repeatable API testing outside the browser. Because Bruno stores requests as plain files directly in Git, teammates can share workflows without cloud accounts or paid workspaces. Bruno is optional; for setup and CLI runs, see the [API Tooling Reference](../reference/api-tooling.md).

### Check liveness and readiness

Now that all services are up and the API contracts are reachable, verify the backend using two standard health probes:

- **Liveness (`GET /api/v1/health`):** Confirms the FastAPI process itself is running and accepting HTTP requests. Expected `200 OK`: `{"status": "healthy"}`.
- **Readiness (`GET /api/v1/ready`):** Confirms the API is ready to serve real traffic by verifying an active connection to PostgreSQL. Expected `200 OK`: `{"status": "ready", "database": "connected"}`.

Verify both endpoints using whichever workflow you prefer:

- **Option 1: CLI via `curl`**

    Liveness:

    ```bash
    curl -fsS http://localhost:8000/api/v1/health
    ```

    Readiness:

    ```bash
    curl -fsS http://localhost:8000/api/v1/ready
    ```

- **Option 2: Interactive via Scalar *(recommended)***
  Open **[Scalar](http://localhost:8000/scalar)** and run both endpoints from the sidebar:

    1. Select **`GET /api/v1/health`** → click **Test Request** → **Send** and verify `200 OK` (`{"status": "healthy"}`).

        <!-- TODO: Replace with macOS GIF of testing GET /api/v1/health in Scalar:
        ![Testing GET /api/v1/health in Scalar](../assets/images/scalar-health-check.gif)
        -->

    2. Select **`GET /api/v1/ready`** → click **Test Request** → **Send** and verify `200 OK` (`{"status": "ready", "database": "connected"}`).

- **Option 3: Interactive via Bruno**
  Open the `collections/rag-pipeline/` collection in [Bruno](https://www.usebruno.com/) and run the **Health** (`GET /api/v1/health`) and **Ready** (`GET /api/v1/ready`) requests to confirm both return `200 OK`.

!!! tip "Blank output or unexpected redirect?"
    If Scalar fails to load or `curl` returns nothing, a `302` redirect, or an HTML `404`, another local process may be bound to port `8000`. Inspect the response headers with `curl -i http://localhost:8000/api/v1/health` and check the port owner with `lsof -nP -iTCP:8000 -sTCP:LISTEN`.

### Test end-to-end persistence

With liveness and readiness passing, confirm that our containerized PostgreSQL database (`db-app`) is accepting and persisting read/write operations—validating the full path from FastAPI through SQLAlchemy to persistent storage before running heavier ingestion workloads:

1. **Create a user (`POST /api/v1/users`):** Write a new user record to PostgreSQL and copy the returned `id`.
2. **Fetch the user (`GET /api/v1/users/{id}`):** Read that record back by `id` to confirm it was committed and persisted.

Run both steps using whichever workflow you prefer:

- **Option 1: CLI via `curl`**

    Create a user (expected: `201 Created` returning the new user object; re-running with the same email returns `409 Conflict`):

    ```bash
    curl -fsS -X POST http://localhost:8000/api/v1/users \
      -H 'Content-Type: application/json' \
      -d '{"email": "you@example.com", "password": "Passw0rd123"}'
    ```

    Copy the returned `id` and verify retrieval from PostgreSQL:

    ```bash
    curl -fsS http://localhost:8000/api/v1/users/<id>
    ```

- **Option 2: Interactive via Scalar *(recommended)***
  In **[Scalar](http://localhost:8000/scalar)**:

    1. Open **`POST /api/v1/users`**, click **Test Request**, and send:

        ```json
        {"email": "you@example.com", "password": "Passw0rd123"}
        ```

    2. Copy the returned `id` from the `201 Created` response, then call **`GET /api/v1/users/{id}`** to confirm the record persisted in PostgreSQL.

- **Option 3: Interactive via Bruno**
  In `collections/rag-pipeline/`, send the **Create User** (`POST /api/v1/users`) request, copy the returned `id`, and run **Get User** (`GET /api/v1/users/{id}`) to verify persistence.

!!! tip "Bonus: Watch the database write live in Dozzle"
    Switch to **`rag-pipeline-app-1`** in **[Dozzle](http://localhost:8080)** before sending your `POST /api/v1/users` request. Because the dev container runs with `DEBUG=true`, you can watch the incoming HTTP request and the exact SQLAlchemy `INSERT INTO users ...` and `COMMIT` statements execute against PostgreSQL in real time.

## Stopping the Stack

### Inspect resource usage

The local stack runs nine containers simultaneously. Even when idle, they reserve meaningful RAM and CPU, while their images, volumes, and cached models occupy several gigabytes of disk space.

Check live CPU and memory usage for this project's containers:

```bash
docker compose -f docker/docker-compose.yml stats --no-stream
```

Check total Docker disk consumption across images, volumes, and build cache:

```bash
docker system df
```

Shutting the stack down when you are done developing frees RAM and battery immediately without losing your database state or cached models.

### Stop the stack

Docker runs all nine services as detached background containers managed by the Docker daemon. Because those containers live independently of your terminal session, closing a window or stopping other local tools leaves them running—which means you need to explicitly spin down the stack when you are done developing:

```bash
just docker::down
```

This stops and removes the disposable container processes and project network—immediately freeing RAM and CPU—while keeping your persistent Docker volumes (databases, vector collections, and cached models) intact for fast restarts.

Expected output:

```text
[+] down 10/10
 ✔ Container rag-pipeline-prefect-worker-1  Removed              3.4s
 ✔ Container rag-pipeline-db-test-1         Removed              0.3s
 ✔ Container rag-pipeline-dozzle-1          Removed              0.3s
 ✔ Container rag-pipeline-app-1             Removed              3.4s
 ✔ Container rag-pipeline-prefect-server-1  Removed              0.5s
 ✔ Container rag-pipeline-db-prefect-1      Removed              0.2s
 ✔ Container rag-pipeline-redis-1           Removed              0.2s
 ✔ Container rag-pipeline-qdrant-1          Removed              0.2s
 ✔ Container rag-pipeline-db-app-1          Removed              0.2s
 ✔ Network rag-pipeline_default             Removed              0.1s
```

<details>
<summary><strong>Running without <code>just</code> (manual command)</strong></summary>

```bash
docker compose -f docker/docker-compose.yml down
```

</details>

### Verify nothing is still running

Confirm that no project containers remain active:

```bash
docker compose -f docker/docker-compose.yml ps
# Expected: empty list (no running services)
```

If you also ran the local docs server, confirm port `8001` has been released:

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
    docker compose -f docker/docker-compose.yml down -v --remove-orphans
    ```

- **Full project data reset (deletes this project's containers, networks, and volumes):**

    ```bash
    just docker::reset
    ```

- **Full project reset including locally built images (forces a clean rebuild next time):**

    ```bash
    docker compose -f docker/docker-compose.yml down -v --rmi local --remove-orphans
    ```

!!! warning "Destructive project reset & host safety"
    - Running `just docker::reset` or `down -v` permanently deletes this project's PostgreSQL databases, Qdrant collections, and cached Docling/Hugging Face model weights. Your next startup will re-download several gigabytes of models.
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