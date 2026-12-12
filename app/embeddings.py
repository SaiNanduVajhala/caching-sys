from sentence_transformers import SentenceTransformer
import numpy as np
from typing import List, Tuple
import logging

logger = logging.getLogger(__name__)

class EmbeddingService:
    def __init__(self):
        """Initialize the embedding service (model loaded lazily on first use)."""
        self._model = None

    def _get_model(self):
        """Lazy-load the embedding model."""
        if self._model is None:
            logger.info("Loading embedding model...")
            self._model = SentenceTransformer('all-MiniLM-L6-v2')
            logger.info("Embedding model loaded")
        return self._model

    def embed(self, text: str) -> List[float]:
        """Convert text to embedding vector"""
        model = self._get_model()
        embedding = model.encode(text, convert_to_tensor=False)
        return embedding.tolist()

    def similarity(self, embedding1: List[float], embedding2: List[float]) -> float:
        """Calculate cosine similarity between two embeddings"""
        vec1 = np.array(embedding1)
        vec2 = np.array(embedding2)

        # Cosine similarity
        similarity = np.dot(vec1, vec2) / (np.linalg.norm(vec1) * np.linalg.norm(vec2))
        return float(similarity)

    def find_similar(self, embedding: List[float], candidates: List[Tuple[str, List[float]]], threshold: float = 0.85) -> List[Tuple[str, float]]:
        """Find similar embeddings from candidates above threshold"""
        results = []
        for key, candidate_embedding in candidates:
            sim_score = self.similarity(embedding, candidate_embedding)
            if sim_score >= threshold:
                results.append((key, sim_score))

        # Sort by similarity score descending
        results.sort(key=lambda x: x[1], reverse=True)
        return results