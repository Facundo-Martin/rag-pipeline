set working-directory := ".."

default:
    @just --list docs

# Serve the Zensical documentation site at http://localhost:8001 (blocks, live-reload)
serve:
    uv run zensical serve -a localhost:8001

# Kill any process listening on port 8001 and serve Zensical
serve-force:
    -lsof -ti TCP:8001 -sTCP:LISTEN | xargs kill -9
    uv run zensical serve -a localhost:8001

# Build the documentation with warnings treated as errors
build:
    uv run zensical build --strict

# Generate architecture diagrams
diagrams:
    @echo "Generating architecture diagrams..."
    @for file in docs/_diagrams/*.py; do uv run python "$file"; done
    @echo "Diagrams generated successfully!"

# Export the OpenAPI 3.1 schema to docs/reference/openapi.json
openapi:
    uv run python -m src.scripts.export_openapi --output docs/reference/openapi.json
