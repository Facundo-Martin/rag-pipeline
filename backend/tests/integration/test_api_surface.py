"""Integration tests for developer-facing API contract surfaces."""

from fastapi.testclient import TestClient

from src.main import create_application


def test_scalar_docs_are_available_in_debug() -> None:
    """The Scalar API reference is served at /scalar in debug mode."""
    app = create_application()
    with TestClient(app) as client:
        response = client.get("/scalar")
    assert response.status_code == 200
    assert "scalar" in response.text.lower()


def test_openapi_schema_is_available() -> None:
    """The OpenAPI 3.x schema is served and lists the health route."""
    app = create_application()
    with TestClient(app) as client:
        response = client.get("/openapi.json")
    assert response.status_code == 200
    body = response.json()
    assert body["openapi"].startswith("3.")
    assert "/api/v1/health" in body["paths"]


def test_root_redirects_to_api_reference() -> None:
    """GET / redirects to the Scalar API reference instead of returning a 404."""
    app = create_application()
    with TestClient(app) as client:
        response = client.get("/", follow_redirects=False)
    assert response.status_code == 307
    assert response.headers["location"] == "/scalar"
