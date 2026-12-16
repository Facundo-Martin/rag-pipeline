# Guides

Task-oriented recipes for working on the backend. Each guide states when to use it, walks through the steps, and ends with a way to verify the result.

## Day-to-day development

- **[Develop a new feature](day-to-day/develop-feature.md):** Take a change from branch to reviewed pull request.
- **[Develop DB models with SQLAlchemy](day-to-day/db-models-and-migrations.md):** Add or update models and generate Alembic migrations.
- **[Testing recipes](day-to-day/testing-recipes.md):** Common test setups and commands.
- **[Add or update documentation](day-to-day/add-or-update-docs.md):** Write, preview, and validate Zensical pages.
- **[Troubleshooting](day-to-day/troubleshooting.md):** Diagnose common local stack failures.

## Blueprints

- **[Set up a production FastAPI backend](blueprints/fastapi-backend.md):** Harden the application for deployment.
- **[Add database persistence](blueprints/database-persistence.md):** Introduce a PostgreSQL-backed feature.
- **[Implement the ETL / ingestion pipeline](blueprints/etl-ingestion.md):** Build an ingestion workflow with Prefect.
- **[Implement the vectorization pipeline](blueprints/vectorization.md):** Chunk, embed, and store documents in Qdrant.
- **[Set up dev tools and scripts](blueprints/dev-tools-and-scripts.md):** Add `just` recipes and developer tooling.
- **[Set up the CI/CD pipeline](blueprints/ci-cd.md):** Validate and ship changes automatically.
- **[Implement the Diátaxis documentation framework](blueprints/diataxis-docs.md):** Organize docs around tutorials, concepts, guides, and reference.
