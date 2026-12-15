# Concepts

Explanations of how the backend is structured and why. Read these when you need the mental model before changing a subsystem.

## Backend

- **[Architecture](backend/architecture.md):** Layering, feature modules, and the request lifecycle.
- **[Design patterns](backend/design-patterns.md):** Conventions used across modules, services, and infrastructure adapters.
- **[Testing strategy](backend/testing-strategy.md):** Unit, integration, and end-to-end coverage.
- **[API contracts & DX](backend/api-contracts-and-dx.md):** Contract-first API visibility, Git-native collections, and deterministic local state.
- **[Continuous development](backend/continuous-development.md):** The local edit, test, and reload loop.
- **[Deployment](backend/deployment.md):** Production topology and runtime configuration.
- **[Observability](backend/observability.md):** Logging, health checks, and readiness signals.

## RAG

- **[RAG architecture](rag/architecture.md):** The pipeline stages from source documents to retrieved context.
- **[Ingestion & document preparation](rag/ingestion-and-document-preparation.md):** Fetching, parsing, and chunking source material.
- **[Vectorization & retrieval](rag/vectorization-and-retrieval.md):** Embeddings, Qdrant collections, and search.
