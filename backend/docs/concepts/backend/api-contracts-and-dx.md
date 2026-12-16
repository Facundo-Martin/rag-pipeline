# API contracts and developer experience

This page explains why the backend standardizes on contract-first API visibility,
Git-native request collections, and deterministic local state.

## Contract-first API visibility

The API's contract is the OpenAPI 3.1 schema generated from the FastAPI app. We treat it
as a first-class artifact, not a side effect of running the server.

The repo exposes the contract in three forms:

- **Live schema** at `/openapi.json` for tooling and clients.
- **Interactive references** at `/scalar` and `/docs` for human exploration.
- **Committed JSON** at `docs/reference/openapi.json` for review.

Keeping a generated schema in the repository makes API changes visible in pull requests.
A route change, response-model change, or field rename shows up as a schema diff, which is
easier to review than inferring behavior from implementation alone.

Scalar and Swagger UI serve different moments: Scalar is a readable reference with request
examples and code snippets; Swagger UI is convenient for quick manual calls. Both read the
same OpenAPI document, so they do not create a second source of truth.

## Git-native, offline-first API collections

Request collections live in `collections/rag-pipeline/` as plain-text Bruno (`.bru`)
files. They are stored next to the code they exercise.

This is deliberate:

- **Reviewable**: request changes are normal Git diffs in pull requests.
- **Reproducible**: every developer and CI job can run the same collection against a local
  environment without a shared cloud workspace.
- **Offline-first**: no account, sync service, or proprietary workspace is required to run
  or inspect requests.
- **Versioned with the API**: when an endpoint changes, the collection can change in the
  same commit.

Bruno is the default collection format because it keeps requests as files instead of
opaque workspace state. The collection complements, rather than replaces, automated tests:
tests assert behavior; collections give developers a ready-made way to exercise real
endpoints.

## Deterministic local state

Local development should converge to a known, testable state without manual database
setup.

The stack uses three guardrails:

- **Migrations on startup**: the Docker app container runs `alembic upgrade head` before
  serving requests, so the schema matches the code.
- **Readiness probe**: `/api/v1/ready` checks database connectivity and returns `503`
  when the API cannot serve real traffic.
- **Idempotent seed**: `just db::seed` inserts demo records only when they are missing.
  Developers can run it repeatedly to reach a usable baseline without duplicating data.

Together these practices reduce "works on my machine" drift: the schema is applied,
readiness is observable, and sample data is created through the same domain services used
by the API.
