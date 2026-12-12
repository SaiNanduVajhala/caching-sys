"""Test configuration and fixtures for prompt cache tests."""
import pytest
import fakeredis
from unittest.mock import patch, MagicMock
import os
import sys

# Add project root to path
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))


@pytest.fixture
def fake_redis():
    """Provide a fake Redis instance for testing."""
    return fakeredis.FakeRedis(decode_responses=True)


@pytest.fixture
def mock_config():
    """Mock configuration for tests."""
    # Patch where config is used (in app.cache), not where it's defined
    with patch("app.cache.config") as mock:
        mock.REDIS_HOST = "localhost"
        mock.REDIS_PORT = 6379
        mock.SIMILARITY_THRESHOLD = 0.85
        mock.CACHE_TTL = 86400 * 30
        mock.LOG_LEVEL = "INFO"
        # CACHE_SEMANTIC_ENABLED can be overridden by individual tests
        mock.CACHE_SEMANTIC_ENABLED = False
        mock.MAX_FALLBACK_ENTRIES = 1000
        mock.CACHE_VERSION = "v1"
        mock.CACHE_NAMESPACE = "prompt-cache"
        mock.ADMIN_API_KEY = "test-admin-key"
        yield mock


@pytest.fixture
def mock_embeddings():
    """Mock embedding service for deterministic tests."""
    # Patch where EmbeddingService is used (in app.cache), not where it's defined
    mock_instance = MagicMock()
    mock_instance.embed.return_value = [0.1] * 384  # Deterministic embedding
    mock_instance.similarity.return_value = 0.9
    mock_instance.find_similar.return_value = []

    with patch("app.cache.EmbeddingService", return_value=mock_instance):
        yield mock_instance


@pytest.fixture
def prompt_cache(fake_redis, mock_config, mock_embeddings):
    """Create a PromptCache instance with fake Redis."""
    from app.cache import PromptCache

    cache = PromptCache()
    cache.redis = fake_redis
    cache.use_redis = True
    cache.embeddings = mock_embeddings
    return cache


@pytest.fixture
def prompt_cache_fallback(mock_config, mock_embeddings):
    """Create a PromptCache instance using fallback (no Redis)."""
    from app.cache import PromptCache

    cache = PromptCache()
    cache.use_redis = False
    cache.embeddings = mock_embeddings
    return cache