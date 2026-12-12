"""Tests for dashboard endpoints."""
import pytest
from unittest.mock import patch, MagicMock
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture
def mock_redis():
    """Mock Redis client."""
    mock_client = MagicMock()
    mock_client.ping.return_value = True
    mock_client.get.return_value = None
    mock_client.scan_iter.return_value = []

    with patch("dashboard.dashboard.get_redis_client", return_value=mock_client):
        yield mock_client


@pytest.fixture
def test_dashboard_app(mock_redis):
    """Create Flask test app with mocked Redis."""
    from flask.testing import FlaskClient
    from dashboard.dashboard import app

    app.config['TESTING'] = True
    return app.test_client()


class TestDashboardIndex:
    """Test dashboard index route."""

    def test_index_serves_static_html(self, test_dashboard_app):
        """Root route should serve the static index.html."""
        response = test_dashboard_app.get("/")
        assert response.status_code == 200
        assert b"Smart Prompt Caching System" in response.data
        content_type = response.headers.get("Content-Type", "")
        if isinstance(content_type, bytes):
            content_type = content_type.decode()
        assert "text/html" in content_type


class TestDashboardHealth:
    """Test dashboard health endpoint."""

    def test_health_returns_ok_when_redis_available(self, test_dashboard_app, mock_redis):
        """Health endpoint should return ok when Redis is available."""
        mock_redis.ping.return_value = True

        response = test_dashboard_app.get("/api/health")
        assert response.status_code == 200
        data = response.get_json()
        assert data["status"] == "ok"
        assert data["cache"] == "redis"

    def test_health_returns_degraded_when_redis_unavailable(self, test_dashboard_app, mock_redis):
        """Health endpoint should return degraded when Redis is unavailable."""
        mock_redis.ping.side_effect = Exception("Connection refused")

        response = test_dashboard_app.get("/api/health")
        assert response.status_code == 200
        data = response.get_json()
        assert data["status"] == "degraded"
        assert data["cache"] == "memory"


class TestDashboardMetrics:
    """Test dashboard metrics endpoint."""

    def test_metrics_returns_all_fields(self, test_dashboard_app, mock_redis):
        """Metrics endpoint should return all required fields."""
        mock_redis.get.side_effect = lambda key: {
            "prompt-cache:v1:metrics:total_requests": "100",
            "prompt-cache:v1:metrics:cache_hits": "75",
            "prompt-cache:v1:metrics:cache_misses": "25",
            "prompt-cache:v1:metrics:tokens_saved": "5000",
            "prompt-cache:v1:metrics:cost_saved": "0.05",
            "prompt-cache:v1:metrics:similarity_sum": "70.0",
            "prompt-cache:v1:metrics:similarity_count": "75",
        }.get(key)
        mock_redis.scan_iter.return_value = ["prompt-cache:v1:cache:key1", "prompt-cache:v1:cache:key2"]

        response = test_dashboard_app.get("/api/metrics")
        assert response.status_code == 200
        data = response.get_json()

        assert "total_requests" in data
        assert "cache_hits" in data
        assert "cache_misses" in data
        assert "hit_rate" in data
        assert "total_tokens_saved" in data
        assert "total_cost_saved" in data
        assert "cached_prompts" in data
        assert "avg_similarity" in data

        assert data["total_requests"] == 100
        assert data["cache_hits"] == 75
        assert data["hit_rate"] == 75.0
        assert data["cached_prompts"] == 2

    def test_metrics_handles_redis_failure_gracefully(self, test_dashboard_app, mock_redis):
        """Metrics endpoint should return empty metrics on Redis failure."""
        mock_redis.get.side_effect = Exception("Redis connection failed")

        response = test_dashboard_app.get("/api/metrics")
        assert response.status_code == 200
        data = response.get_json()

        # Should return zeros instead of error
        assert data["total_requests"] == 0
        assert data["cache_hits"] == 0
        assert data["cached_prompts"] == 0

    def test_metrics_uses_scan_not_keys(self, test_dashboard_app, mock_redis):
        """Metrics should use SCAN to count cached prompts."""
        mock_redis.get.return_value = "0"
        mock_redis.scan_iter.return_value = ["key1", "key2", "key3"]

        response = test_dashboard_app.get("/api/metrics")
        assert response.status_code == 200

        # Verify scan_iter was called with correct pattern
        mock_redis.scan_iter.assert_called()
        call_args = mock_redis.scan_iter.call_args
        assert "prompt-cache:v1:cache:*" in str(call_args)


class TestDashboardStaticFiles:
    """Test that static files are served correctly."""

    def test_static_js_served(self, test_dashboard_app):
        """JavaScript file should be served."""
        response = test_dashboard_app.get("/static/script.js")
        assert response.status_code == 200
        assert "updateMetrics" in response.get_data(as_text=True)

    def test_static_css_served(self, test_dashboard_app):
        """CSS file should be served."""
        response = test_dashboard_app.get("/static/style.css")
        assert response.status_code == 200
        assert "metric-card" in response.get_data(as_text=True)


# Run with: python -m pytest tests/test_dashboard.py -v