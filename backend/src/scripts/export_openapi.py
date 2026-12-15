"""Export the FastAPI OpenAPI schema to a JSON file."""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from fastapi.openapi.utils import get_openapi

from src.main import create_application


def generate_openapi_schema() -> dict[str, object]:
    """Generate the OpenAPI schema without serving the API."""
    app = create_application()
    return get_openapi(
        title=app.title,
        version=app.version,
        description=app.description,
        routes=app.routes,
    )


def export_openapi_schema(output_path: Path) -> Path:
    """Write the OpenAPI schema to ``output_path`` as formatted JSON."""
    schema = generate_openapi_schema()
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(
        json.dumps(schema, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    return output_path


def main() -> None:
    """Parse CLI arguments and export the OpenAPI schema."""
    parser = argparse.ArgumentParser(description="Export the FastAPI OpenAPI schema.")
    parser.add_argument(
        "--output",
        type=Path,
        default=Path("docs/reference/openapi.json"),
        help="Path to the generated OpenAPI JSON file.",
    )
    args = parser.parse_args()
    path = export_openapi_schema(args.output)
    print(f"OpenAPI schema exported to {path}")


if __name__ == "__main__":
    main()
