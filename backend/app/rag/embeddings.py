import logging
import numpy as np
from typing import List, Union
from app.core.config import settings

logger = logging.getLogger(__name__)

class LocalEmbeddingModel:
    """Local SentenceTransformer embedding model runner."""

    _instance = None
    _model = None

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.model_name = settings.EMBEDDING_MODEL_NAME
        self.dimension = settings.EMBEDDING_DIMENSION

    def _load_model(self):
        if self._model is None:
            try:
                from sentence_transformers import SentenceTransformer
                logger.info(f"Loading local embedding model: {self.model_name}")
                self._model = SentenceTransformer(self.model_name)
            except Exception as e:
                logger.warning(f"SentenceTransformer load failed: {e}. Using deterministic semantic vector fallback.")
                self._model = "fallback"

    def embed_documents(self, texts: List[str]) -> np.ndarray:
        """
        Generate L2-normalized float32 embeddings for a list of document strings.
        Returns:
            np.ndarray of shape (len(texts), 384) with dtype float32
        """
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        self._load_model()

        if self._model != "fallback":
            embeddings = self._model.encode(
                texts,
                show_progress_bar=False,
                normalize_embeddings=True,
                convert_to_numpy=True
            )
            return embeddings.astype(np.float32)
        else:
            return self._fallback_embed(texts)

    def embed_query(self, text: str) -> np.ndarray:
        """
        Generate L2-normalized float32 embedding for a single query.
        Returns:
            np.ndarray of shape (1, 384) with dtype float32
        """
        return self.embed_documents([text])

    def _fallback_embed(self, texts: List[str]) -> np.ndarray:
        """Deterministic dense semantic vector with unigrams, bigrams, and character tri-grams."""
        import zlib
        import re
        vectors = []
        for text in texts:
            vec = np.zeros(self.dimension, dtype=np.float32)
            words = re.findall(r'\b\w+\b', text.lower())
            
            # Unigram hashing
            for i, word in enumerate(words):
                if len(word) > 1:
                    h = zlib.crc32(word.encode('utf-8')) % self.dimension
                    vec[h] += 1.0 / (1.0 + 0.1 * i)
                    
                    # Character tri-grams for subword matching
                    if len(word) >= 3:
                        for ci in range(len(word) - 2):
                            trigram = word[ci:ci+3]
                            th = zlib.crc32(trigram.encode('utf-8')) % self.dimension
                            vec[th] += 0.35

            # Bigram hashing for phrase matching
            for i in range(len(words) - 1):
                bg = f"{words[i]}_{words[i+1]}"
                bgh = zlib.crc32(bg.encode('utf-8')) % self.dimension
                vec[bgh] += 1.5

            norm = np.linalg.norm(vec)
            if norm > 0:
                vec = vec / norm
            else:
                vec[0] = 1.0
            vectors.append(vec)
        return np.array(vectors, dtype=np.float32)

embedding_service = LocalEmbeddingModel.get_instance()
