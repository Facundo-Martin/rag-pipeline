# CLI and dev commands

The backend uses a modular `justfile` (`just/*.justfile`) as the command surface for
development, QA, docs, and database tasks. Run commands from `backend/`.

List available recipes:

```bash
just
just --list
```

## Docker / stack

```bash
just docker::dev       # start containers (detached) and serve docs on :8001 (blocks the terminal)
just docker::dev-d     # start containers only (detached, no docs server)
just docker::rebuild   # rebuild the dev image and restart (after dependency/Dockerfile changes)
just docker::build     # build the dev image only
just docker::logs      # follow app logs
just docker::down      # stop containers (volumes are kept)
```

### Diagnostics and cleanup

When something behaves strangely (a port is taken, you suspect two stacks, builds are slow), start with `doctor` and escalate only if needed:

```bash
just docker::doctor        # read-only: projects, containers, port owners, volumes, disk usage
just docker::reset         # remove containers AND all volumes (databases, Qdrant, Redis, model caches)
just docker::prune-cache   # delete the whole Docker build cache (next build is cold)
just docker::nuke          # reset + remove the dev image + prune cache + stop the docs server
just docker::clean-legacy  # remove the old pre-rename "docker" project (containers, volumes, images)
```

`reset`, `prune-cache`, `nuke` and `clean-legacy` ask for confirmation; pass `just --yes docker::reset` to skip the prompt.

The Compose project is named `rag-pipeline` (set by `name:` in `docker/docker-compose.yml`), so containers, the network (`rag-pipeline_default`) and volumes (`rag-pipeline_*`) are easy to recognise. `doctor` flags leftovers from the earlier directory-derived `docker` project.

### Container dashboards (optional)

Two ways to watch the stack beyond `just docker::logs`:

**Dozzle (web, zero install)** — part of the compose stack, serving every container's live logs at [http://localhost:8080](http://localhost:8080). Nothing to install or start beyond the stack itself.

**lazydocker (terminal UI)** — panels for containers, images, volumes, logs and stats, similar to what Turborepo/SST render for their stacks:

```bash
just docker::tui   # uses the host binary if installed, otherwise runs it via Docker
```

For the (recommended) native install:

```bash
brew install lazydocker   # macOS/Linux; scoop/choco on Windows
```

`dev` and `dev-d` do not pass `--build`; Compose builds the image only if it does not exist yet.
Use `rebuild` after changing `pyproject.toml`, `uv.lock`, or `docker/Dockerfile.dev`.

Raw equivalent for starting the stack:

```bash
docker compose -f docker/docker-compose.yml up -d
```

## Database

```bash
just db::upgrade                          # apply Alembic migrations
just db::migrate "add_users_table"        # generate a migration
just db::seed                             # insert idempotent local demo data
```

`just db::seed` creates a demo user (`demo@example.com`) and sample
`arxiv_documents` rows when they do not already exist. It is safe to run repeatedly.

## Quality

```bash
just qa::test      # pytest
just qa::lint      # ruff check
just qa::format    # ruff fix + format
just qa::pylint    # pylint src tests
just qa::docker    # hadolint Dockerfiles
just qa::bruno     # run Bruno collection (requires Bruno CLI)
```

## Documentation and API contracts

```bash
just docs::serve     # serve Zensical docs at http://localhost:8001 (live-reload)
just docs::build     # build docs with strict checks
just docs::diagrams  # generate architecture diagrams
just docs::openapi   # export OpenAPI 3.1 schema to docs/reference/openapi.json
```

## Smoke test

`just smoke-test` performs a quick check against a running API:

```bash
just smoke-test
```

It verifies:

- `GET /api/v1/health`
- `GET /api/v1/ready`
- `GET /openapi.json`

Override the target URL:

```bash
BASE_URL=http://localhost:8000 just smoke-test
```
