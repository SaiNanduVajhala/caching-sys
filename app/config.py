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

    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")

config = Config()