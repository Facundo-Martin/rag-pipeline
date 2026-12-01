# Getting started

This tutorial brings up the local environment for the RAG Pipeline backend.

## 1. Install dependencies

Run all commands from the `backend/` directory:

```bash
uv sync --all-extras --dev
```

## 2. Start infrastructure services

```bash
just docker::dev-d
```

Expected: PostgreSQL, Redis, and Qdrant containers are running.

## 3. Run the API

```bash
just dev
```

Expected: the API is available at `http://localhost:8000`.

## 4. Check service health

```bash
curl http://localhost:8000/health
```

Expected: a successful health response.

## 5. Serve the documentation

```bash
just docs::serve
```

Expected: Zensical serves the site locally on `localhost:8000`, or the next free port from the fallback list.

## Next steps

- [Running scripts](running-scripts.md)
- [Develop a new feature](../guides/day-to-day/develop-feature.md)
- [Reference](../reference/index.md)
