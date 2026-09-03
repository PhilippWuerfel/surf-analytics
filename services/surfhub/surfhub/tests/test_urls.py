from django.urls import resolve


def test_health_endpoint(client):
    response = client.get("/health/")

    assert response.status_code == 200
    assert response.json() == {"status": "healthy", "service": "surfhub"}
    assert resolve("/health/").url_name == "health_check"


def test_metrics_endpoint_is_not_exposed(client):
    response = client.get("/metrics")

    assert response.status_code == 404
