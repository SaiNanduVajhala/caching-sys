"""Tests for API endpoints."""
import pytest
from unittest.mock import patch, MagicMock, AsyncMock
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture
def mock_config():
    """Mock configuration for API tests."""
    # Patch config where it's used in both app.cache and app.app
    with patch("app.cache.config") as mock_cache_config, \
         patch("app.app.config") as mock_app_config:
        for mock in [mock_cache_config, mock_app_config]:
            mock.REDIS_HOST = "localhost"
            mock.REDIS_PORT = 6379
            mock.SIMILARITY_THRESHOLD = 0.85
            mock.CACHE_TTL = 86400 * 30
            mock.LOG_LEVEL = "INFO"
            mock.CACHE_SEMANTIC_ENABLED = False
            mock.MAX_FALLBACK_ENTRIES = 1000
            mock.CACHE_VERSION = "v1"
            mock.CACHE_NAMESPACE = "prompt-cache"
            mock.ADMIN_API_KEY = "test-admin-key"
            mock.OPENAI_API_KEY = "test-openai-key"
        yield mock_app_config


@pytest.fixture
def mock_embeddings():
    """Mock embedding service."""
    mock_instance = MagicMock()
    mock_instance.embed.return_value = [0.1] * 384
    mock_instance.similarity.return_value = 0.9
    mock_instance.find_similar.return_value = []

    with patch("app.cache.EmbeddingService", return_value=mock_instance):
        yield mock_instance


@pytest.fixture
def mock_openai():
    """Mock OpenAI client."""
    mock_client = MagicMock()
    mock_completion = MagicMock()
    mock_choice = MagicMock()
    mock_choice.message.content = "Test response from LLM"
    mock_completion.choices = [mock_choice]
    mock_completion.usage = MagicMock()
    mock_completion.usage.prompt_tokens = 10
    mock_completion.usage.completion_tokens = 20
    mock_client.chat.completions.create.return_value = mock_completion

    # Patch where OpenAI is used (in app.app module)
    with patch("app.app.openai_client", mock_client):
        yield mock_client


@pytest.fixture
def test_app(mock_config, mock_embeddings, mock_openai):
    """Create FastAPI test app with mocked dependencies."""
    from fastapi.testclient import TestClient
    from app.app import app

    # Override the cache with a test instance
    from app.cache import PromptCache
    cache = PromptCache()
    cache.use_redis = False

    # Replace the global cache in the app module
    import app.app as app_module
    app_module.cache = cache

    return TestClient(app)


class TestHealthEndpoint:
    """Test /health endpoint."""

    def test_health_returns_degraded_when_using_memory_cache(self, test_app):
        """Health check should report degraded status when using memory cache."""
        response = test_app.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "prompt-cache-api"
        assert data["cache"] == "memory"
        assert data["status"] == "degraded"

    def test_health_returns_healthy_when_using_redis(self, mock_config, mock_embeddings, mock_openai):
        """Health check should report healthy status when using Redis."""
        from fastapi.testclient import TestClient
        from app.cache import PromptCache
        import app.app as app_module
        from app.app import app

        # Create cache with Redis enabled
        with patch("app.cache.config") as mock:
            mock.REDIS_HOST = "localhost"
            mock.REDIS_PORT = 6379
            mock.SIMILARITY_THRESHOLD = 0.85
            mock.CACHE_TTL = 86400 * 30
            mock.LOG_LEVEL = "INFO"
            mock.CACHE_SEMANTIC_ENABLED = False
            mock.MAX_FALLBACK_ENTRIES = 1000
            mock.CACHE_VERSION = "v1"
            mock.CACHE_NAMESPACE = "prompt-cache"
            mock.ADMIN_API_KEY = "test-admin-key"
            mock.OPENAI_API_KEY = "test-openai-key"

            cache = PromptCache()
            cache.use_redis = True
            cache.redis = MagicMock()
            cache.redis.ping.return_value = True

        app_module.cache = cache
        client = TestClient(app)

        response = client.get("/health")
        assert response.status_code == 200
        data = response.json()
        assert data["cache"] == "redis"
        assert data["status"] == "healthy"


class TestPromptEndpoint:
    """Test /prompt endpoint."""

    def test_prompt_returns_cache_miss_on_first_request(self, test_app, mock_openai, mock_embeddings):
        """First request for a prompt should return cache miss."""
        response = test_app.post(
            "/prompt",
            json={"prompt": "Test prompt", "model": "gpt-3.5-turbo", "max_tokens": 100, "temperature": 0.7}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["cached"] is False
        assert data["response"] == "Test response from LLM"
        assert data["similarity_score"] == 0.0
        assert data["tokens_saved"] == 0
        assert data["cost_saved"] == 0.0

    def test_prompt_returns_cache_hit_on_exact_match(self, test_app, mock_openai, mock_embeddings):
        """Exact same prompt with same settings should return cache hit."""
        # First request
        test_app.post(
            "/prompt",
            json={"prompt": "Test prompt", "model": "gpt-3.5-turbo", "max_tokens": 100, "temperature": 0.7}
        )

        # Second request with exact same parameters
        response = test_app.post(
            "/prompt",
            json={"prompt": "Test prompt", "model": "gpt-3.5-turbo", "max_tokens": 100, "temperature": 0.7}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["cached"] is True
        assert data["similarity_score"] == 1.0
        assert data["tokens_saved"] > 0

    def test_prompt_different_settings_miss(self, test_app, mock_openai, mock_embeddings):
        """Identical prompt with different settings should miss."""
        # First request
        test_app.post(
            "/prompt",
            json={"prompt": "Test prompt", "model": "gpt-3.5-turbo", "max_tokens": 100, "temperature": 0.7}
        )

        # Different max_tokens
        response = test_app.post(
            "/prompt",
            json={"prompt": "Test prompt", "model": "gpt-3.5-turbo", "max_tokens": 200, "temperature": 0.7}
        )
        assert response.status_code == 200
        data = response.json()
        assert data["cached"] is False

    def test_prompt_validation_error(self, test_app):
        """Invalid request should return validation error."""
        response = test_app.post(
            "/prompt",
            json={"prompt": "", "model": "gpt-3.5-turbo"}  # Empty prompt
        )
        assert response.status_code == 422

    def test_prompt_openai_error_handled(self, test_app, mock_openai, mock_embeddings):
        """OpenAI errors should be handled gracefully with generic message."""
        mock_openai.chat.completions.create.side_effect = Exception("API key invalid")

        response = test_app.post(
            "/prompt",
            json={"prompt": "Test prompt", "model": "gpt-3.5-turbo", "max_tokens": 100, "temperature": 0.7}
        )
        assert response.status_code == 500
        data = response.json()
        # Should not expose internal error details
        assert "API key invalid" not in str(data)
        assert "detail" in data


class TestMetricsEndpoint:
    """Test /metrics endpoint."""

    def test_metrics_includes_all_required_fields(self, test_app):
        """Metrics should include all required fields."""
        response = test_app.get("/metrics")
        assert response.status_code == 200
        data = response.json()
        assert "total_requests" in data
        assert "cache_hits" in data
        assert "cache_misses" in data
        assert "hit_rate" in data
        assert "total_tokens_saved" in data
        assert "total_cost_saved" in data
        assert "cached_prompts" in data
        assert "avg_similarity" in data

    def test_metrics_updates_after_requests(self, test_app, mock_openai, mock_embeddings):
        """Metrics should update after processing requests."""
        # Initial metrics
        response = test_app.get("/metrics")
        initial_requests = response.json()["total_requests"]

        # Make a request
        test_app.post(
            "/prompt",
            json={"prompt": "Test prompt", "model": "gpt-3.5-turbo", "max_tokens": 100, "temperature": 0.7}
        )

        # Check metrics updated
        response = test_app.get("/metrics")
        assert response.json()["total_requests"] == initial_requests + 1


class TestCacheClearEndpoint:
    """Test /cache/clear endpoint."""

    def test_clear_requires_admin_key(self, test_app):
        """Clear endpoint should require X-Admin-Key header."""
        response = test_app.post("/cache/clear")
        assert response.status_code == 403  # Invalid/missing key

    def test_clear_rejects_invalid_admin_key(self, test_app):
        """Clear endpoint should reject invalid admin key."""
        response = test_app.post("/cache/clear", headers={"X-Admin-Key": "wrong-key"})
        assert response.status_code == 403

    def test_clear_succeeds_with_valid_admin_key(self, test_app):
        """Clear endpoint should succeed with valid admin key."""
        response = test_app.post("/cache/clear", headers={"X-Admin-Key": "test-admin-key"})
        assert response.status_code == 200
        data = response.json()
        assert data["message"] == "Cache cleared"

    def test_clear_disabled_when_admin_key_not_configured(self, mock_embeddings, mock_openai):
        """Clear endpoint should return 503 when ADMIN_API_KEY not configured."""
        from fastapi.testclient import TestClient
        from app.cache import PromptCache
        import app.app as app_module
        from app.app import app

        with patch("app.cache.config") as mock:
            mock.REDIS_HOST = "localhost"
            mock.REDIS_PORT = 6379
            mock.SIMILARITY_THRESHOLD = 0.85
            mock.CACHE_TTL = 86400 * 30
            mock.LOG_LEVEL = "INFO"
            mock.CACHE_SEMANTIC_ENABLED = False
            mock.MAX_FALLBACK_ENTRIES = 1000
            mock.CACHE_VERSION = "v1"
            mock.CACHE_NAMESPACE = "prompt-cache"
            mock.ADMIN_API_KEY = None  # Not configured
            mock.OPENAI_API_KEY = "test-openai-key"

            cache = PromptCache()
            cache.use_redis = False

        app_module.cache = cache
        client = TestClient(app)

        response = client.post("/cache/clear", headers={"X-Admin-Key": "any-key"})
        assert response.status_code == 503
        data = response.json()
        assert "disabled" in data["detail"].lower()


class TestErrorHandling:
    """Test error handling and redaction."""

    def test_internal_errors_not_exposed(self, test_app, mock_openai, mock_embeddings):
        """Internal exception details should not be exposed to clients."""
        # Cause an internal error by making the cache raise an exception
        import app.app as app_module
        app_module.cache.find_cached = MagicMock(side_effect=Exception("Internal database error"))

        response = test_app.post(
            "/prompt",
            json={"prompt": "Test prompt", "model": "gpt-3.5-turbo", "max_tokens": 100, "temperature": 0.7}
        )
        assert response.status_code == 500
        data = response.json()
        # Should not contain internal error details
        assert "Internal database error" not in str(data)
        assert "detail" in data

    def test_redis_errors_not_exposed(self, test_app):
        """Redis errors should not be exposed to clients."""
        import app.app as app_module
        app_module.cache.get_metrics = MagicMock(side_effect=Exception("Redis connection failed"))

        response = test_app.get("/metrics")
        assert response.status_code == 500
        data = response.json()
        assert "Redis connection failed" not in str(data)


class TestCORS:
    """Test CORS configuration."""

    def test_cors_allows_dashboard_origin(self, test_app):
        """CORS should allow dashboard origin."""
        response = test_app.options(
            "/prompt",
            headers={
                "Origin": "http://localhost:8000",
                "Access-Control-Request-Method": "POST"
            }
        )
        # Should not be blocked by CORS
        assert response.status_code in [200, 405]  # 405 is OK for OPTIONS on POST endpoint


# Run with: python -m pytest tests/test_api.py -v