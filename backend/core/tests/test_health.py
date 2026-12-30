from unittest.mock import patch

import pytest
from django.db import OperationalError


@pytest.mark.django_db
def test_health_is_public_and_ok(client):
    response = client.get("/api/v1/health")

    assert response.status_code == 200
    assert response.json() == {"success": True, "data": {"status": "ok"}}


def test_health_hides_database_error_details(client):
    with patch("core.views.connection.cursor", side_effect=OperationalError("secret-host")):
        response = client.get("/api/v1/health")

    assert response.status_code == 503
    assert response.json()["error"]["code"] == "database_unavailable"
    assert "secret-host" not in response.content.decode()


def test_live_does_not_use_the_database(client):
    with patch("core.views.connection.cursor", side_effect=AssertionError("used the database")):
        assert client.get("/api/v1/health/live").status_code == 200
