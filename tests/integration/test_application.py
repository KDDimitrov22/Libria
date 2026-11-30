"""Phase 1 application integration tests."""

from __future__ import annotations


def test_health_endpoint(client):
    response = client.get("/health")

    assert response.status_code == 200
    assert response.get_json() == {"service": "libria", "status": "ok"}


def test_landing_page(client):
    response = client.get("/")

    assert response.status_code == 200
    assert b"Libria" in response.data
