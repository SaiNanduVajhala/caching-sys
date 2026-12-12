import os
from dotenv import load_dotenv

load_dotenv()

class Config:
    # Redis settings
    REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
    REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))

    # LLM settings
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")

    # Cache settings
    SIMILARITY_THRESHOLD = float(os.getenv("SIMILARITY_THRESHOLD", 0.85))
    CACHE_TTL = 86400 * 30  # 30 days in seconds
    # Semantic matching is opt-in (default: false)
    CACHE_SEMANTIC_ENABLED = os.getenv("CACHE_SEMANTIC_ENABLED", "false").lower() == "true"
    # Maximum entries in fallback in-memory cache
    MAX_FALLBACK_ENTRIES = int(os.getenv("MAX_FALLBACK_ENTRIES", 1000))
    # Cache version for key namespacing
    CACHE_VERSION = "v1"
    # Key namespace prefix
    CACHE_NAMESPACE = "prompt-cache"

    # Admin API key for destructive operations
    ADMIN_API_KEY = os.getenv("ADMIN_API_KEY")

    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

config = Config()