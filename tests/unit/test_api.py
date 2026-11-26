"""Tests of the API application: version prefix, health route, OpenAPI document."""

import re

from fastapi.testclient import TestClient
from starlette.routing import Mount, Route

from mycoach.api.app import API_PREFIX, Status, create_app


def test_the_health_route_answers_under_the_version_prefix() -> None:
    """The server says it answers, under `/api/v1`."""
    client = TestClient(create_app())

    response = client.get(f"{API_PREFIX}/health")

    assert response.status_code == 200
    assert response.json() == {"status": Status.OK}


def test_every_route_is_versioned() -> None:
    """No route or mount, the OpenAPI document and the docs files included, lives outside it."""
    paths = [route.path for route in create_app().routes if isinstance(route, (Route, Mount))]

    assert f"{API_PREFIX}/openapi.json" in paths
    assert f"{API_PREFIX}/docs/assets" in paths
    assert all(path.startswith(f"{API_PREFIX}/") for path in paths)


def test_the_documentation_page_loads_nothing_from_a_third_party() -> None:
    """The Swagger UI page and its files come from the API; FastAPI's CDN pages are off."""
    client = TestClient(create_app())

    page = client.get(f"{API_PREFIX}/docs")
    files = re.findall(r'(?:src|href)="([^"]+)"', page.text)

    assert page.status_code == 200
    assert files
    assert all(path.startswith(f"{API_PREFIX}/docs/assets/") for path in files)
    assert all(client.get(path).status_code == 200 for path in files)
    assert "http://" not in page.text
    assert "https://" not in page.text
    assert '"validatorUrl": null' in page.text
    assert client.get("/docs").status_code == 404
    assert client.get("/redoc").status_code == 404
