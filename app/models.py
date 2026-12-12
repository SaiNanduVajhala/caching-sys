from pydantic import BaseModel, Field
from typing import Optional
from datetime import datetime

class PromptRequest(BaseModel):
    prompt: str = Field(..., min_length=1, max_length=10000)
    model: str = Field(default="gpt-3.5-turbo")
    max_tokens: int = Field(default=500, ge=1, le=4000)
    temperature: float = Field(default=0.7, ge=0.0, le=2.0)

class CacheEntry(BaseModel):
    prompt_hash: str
    prompt: str
    response: str
    embedding: list
    model: str
    tokens_used: int
    cost: float
    created_at: datetime
    hits: int = 0

class CacheHit(BaseModel):
    cached: bool
    response: str
    similarity_score: float
    tokens_saved: int
    cost_saved: float
    cache_age_seconds: int

class MetricsResponse(BaseModel):
    total_requests: int
    cache_hits: int
    cache_misses: int
    hit_rate: float
    total_tokens_saved: int
    total_cost_saved: float
    avg_similarity: float
    cached_prompts: int = 0