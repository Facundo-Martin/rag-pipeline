# RAG Pipeline

Backend for ingesting documents, vectorizing their contents, and building a retrieval-augmented generation pipeline. It combines FastAPI for the HTTP layer, PostgreSQL for relational data, Qdrant for vector search, Redis for caching and task brokering, and Prefect for workflow orchestration.

## Choose a path

The documentation follows the [Diátaxis](https://diataxis.fr/) framework:

- **[Tutorials](tutorials/index.md):** Learn by building. Start from a fresh clone and reach a running stack.
- **[Concepts](concepts/index.md):** Understand the architecture, design decisions, and RAG data flow.
- **[Guides](guides/index.md):** Solve a specific task, such as adding an endpoint, a migration, or a CI job.
- **[Reference](reference/index.md):** Look up exact commands, endpoints, schemas, and configuration.

## Quick links

- [Getting started](tutorials/getting-started.md) — stand up the local stack and verify it.
- [API reference](reference/api.md) — HTTP endpoints and the OpenAPI contract.
- [CLI & dev commands](reference/cli-and-dev-commands.md) — `just` recipes and scripts.
- [API tooling](reference/api-tooling.md) — Scalar, Swagger UI, and Bruno collections.
