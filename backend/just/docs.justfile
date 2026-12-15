set working-directory := ".."

default:
    @just --list docs

# Serve the Zensical documentation site locally with live-reload
serve:
    #!/usr/bin/env bash
    set -euo pipefail
    for address in localhost:8000 localhost:8001 localhost:8002; do
      uv run zensical serve -a "$address" && exit 0
      status=$?
      if [ "$status" -ne 1 ]; then exit "$status"; fi
    done
    exit 1

# Kill any process on port 8000 and serve Zensical
serve-force:
    -lsof -ti:8000 | xargs kill -9
    uv run zensical serve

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
