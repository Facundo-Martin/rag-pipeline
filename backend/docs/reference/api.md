# API reference

The HTTP API is implemented with FastAPI. The authoritative machine-readable contract is
the OpenAPI 3.1 schema:

- Live schema: `http://localhost:8000/openapi.json`
- Interactive reference (Scalar): `http://localhost:8000/scalar`
- Swagger UI: `http://localhost:8000/docs`
- Committed schema: [`openapi.json`](openapi.json)

For request collections and schema export commands, see [API tooling](api-tooling.md).

## Current endpoints

### Health

- `GET /api/v1/health` — liveness probe. Returns `{"status":"healthy"}`.
- `GET /api/v1/ready` — readiness probe. Returns database connectivity status; returns
  `503` when the database is unavailable.

### Users

- `POST /api/v1/users` — register a user.
- `GET /api/v1/users/{user_id}` — fetch a user by public UUID.

### Ingestion

The ingestion module currently runs as a Prefect workflow (`src/modules/ingestion/workflows.py`)
and does not expose HTTP endpoints yet. The workflow can be run locally through the
module's `__main__` entrypoint.
