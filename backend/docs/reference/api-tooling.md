# API tooling

This page documents the API contracts and request-running tools available in local
development.

## Interactive API references

The FastAPI app exposes three contract surfaces in non-production environments
(`ENVIRONMENT=development`, which is the default; `debug` is enabled unless explicitly
disabled):

| Endpoint | Purpose |
| --- | --- |
| `http://localhost:8000/scalar` | Scalar interactive API reference. Use it to browse endpoints, inspect schemas, and generate request snippets. |
| `http://localhost:8000/docs` | Swagger UI. Useful for quick in-browser "try it out" requests. |
| `http://localhost:8000/redoc` | ReDoc reference view. |
| `http://localhost:8000/openapi.json` | Raw OpenAPI 3.1 schema served by FastAPI. |

These endpoints are disabled in production because `create_application()` only mounts
docs when `settings.debug` is true.

## Regenerating the committed OpenAPI schema

The repository keeps a generated schema at `docs/reference/openapi.json` for review and
contract diffs.

Regenerate it after API changes:

```bash
just docs::openapi
```

Or without `just`:

```bash
uv run python -m src.scripts.export_openapi --output docs/reference/openapi.json
```

Commit the updated `docs/reference/openapi.json` when endpoint contracts change.

## Bruno collection

The repository includes a Git-native Bruno collection at `collections/rag-pipeline/`.
It contains ready-to-run requests for health checks and the users flow, plus a note about
the ingestion workflow (ingestion currently runs as a Prefect workflow, not an HTTP API).

### Open in Bruno desktop

1. Install Bruno from [usebruno.com](https://www.usebruno.com/).
2. Open the collection directory: `backend/collections/rag-pipeline`.
3. Select the `local` environment.
4. Confirm `baseUrl` is `http://localhost:8000` (or point it at another running API).

The `local` environment also defines `userId`; the "Create User" request stores the
created user's id into `userId` so "Get User" can be run immediately after.

### Run from the CLI

Bruno's CLI is optional. To use it, install it with the node package manager of your choice (Node 18+):

```bash
npm install -g @usebruno/cli
```

Then run the collection:

```bash
just qa::bruno
```

Or without `just`:

```bash
cd collections/rag-pipeline
bru run --env local
```

The API must be running before executing the collection.

## Smoke test

For a fast sanity check against a running stack:

```bash
just smoke-test
```

The recipe checks `/api/v1/health`, `/api/v1/ready`, and `/openapi.json`. Override the
target with `BASE_URL`:

```bash
BASE_URL=http://localhost:8000 just smoke-test
```
