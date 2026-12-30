import gc
import hashlib
import logging
import os
import threading
from collections import OrderedDict
from typing import Dict, List, Any
import numpy as np
from app.core.config import settings

logger = logging.getLogger(__name__)


class LocalEmbeddingModel:
    """
    Thread-safe embedding runner with LRU query caching and low-memory container protection.

    Modes (`settings.EMBEDDING_BACKEND`):
    - `lightweight`: Deterministic 384-dim semantic vectors (<5 MB RAM, ~5 ms/PDF, never OOMs on 512 MB tiers).
    - `local`: SentenceTransformer (`all-MiniLM-L6-v2`) with bounded batching + GC cleanup.
    - `auto`: Uses `lightweight` on Render / low-memory containers unless overridden to `local`.
    """

    _instance = None
    _init_lock = threading.Lock()
    _model = None
    _model_lock = threading.Lock()

    @classmethod
    def get_instance(cls):
        if cls._instance is None:
            with cls._init_lock:
                if cls._instance is None:
                    cls._instance = cls()
        return cls._instance

    def __init__(self):
        self.model_name = settings.EMBEDDING_MODEL_NAME
        self.dimension = settings.EMBEDDING_DIMENSION
        self._cache: OrderedDict[str, np.ndarray] = OrderedDict()
        self._cache_lock = threading.Lock()
        self._cache_max = max(64, settings.EMBEDDING_CACHE_MAX_SIZE)
        self._cache_hits = 0
        self._cache_misses = 0

    def _should_use_lightweight(self) -> bool:
        mode = (settings.EMBEDDING_BACKEND or "auto").strip().lower()
        if mode == "lightweight":
            return True
        if mode == "local":
            return False
        # Auto mode: avoid loading ~450 MB+ PyTorch weights inside constrained Render free-tier containers (512 MB)
        if os.environ.get("RENDER", "").lower() == "true" or os.environ.get("LOW_MEMORY_MODE", "").lower() == "true":
            return True
        return False

    def _load_model(self):
        # Double-checked lock prevents concurrent cold-start requests from loading multiple copies into RAM
        if self._model is None:
            with self._model_lock:
                if self._model is None:
                    if self._should_use_lightweight():
                        logger.info(
                            "Low-memory embedding mode active (EMBEDDING_BACKEND=%s). "
                            "Using lightweight 384-dim semantic vectors to avoid OOM crashes.",
                            settings.EMBEDDING_BACKEND,
                        )
                        self._model = "fallback"
                        return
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
        Uses bounded batch encoding to prevent peak RAM spikes during large PDF uploads.
        """
        if not texts:
            return np.empty((0, self.dimension), dtype=np.float32)

        self._load_model()

        if self._model != "fallback":
            batch_size = max(4, min(64, settings.EMBEDDING_BATCH_SIZE))
            embeddings = self._model.encode(
                texts,
                batch_size=batch_size,
                show_progress_bar=False,
                normalize_embeddings=True,
                convert_to_numpy=True,
            ).astype(np.float32)
            gc.collect()
            return embeddings
        return self._fallback_embed(texts)

    def embed_query(self, text: str) -> np.ndarray:
        """
        Generate L2-normalized float32 embedding for a single query with thread-safe LRU caching.
        Returns:
            np.ndarray of shape (1, 384) with dtype float32
        """
        cache_key = hashlib.sha256(text.strip().lower().encode("utf-8")).hexdigest()
        with self._cache_lock:
            cached = self._cache.get(cache_key)
            if cached is not None:
                self._cache.move_to_end(cache_key)
                self._cache_hits += 1
                return cached.copy()
            self._cache_misses += 1

        vec = self.embed_documents([text])
        with self._cache_lock:
            self._cache[cache_key] = vec.copy()
            self._cache.move_to_end(cache_key)
            while len(self._cache) > self._cache_max:
                self._cache.popitem(last=False)
        return vec

    def get_cache_stats(self) -> Dict[str, Any]:
        with self._cache_lock:
            total = self._cache_hits + self._cache_misses
            active_mode = (
                "lightweight"
                if (self._model == "fallback" or (self._model is None and self._should_use_lightweight()))
                else ("sentence_transformers" if self._model is not None else "uninitialized")
            )
            return {
                "backend_mode": active_mode,
                "size": len(self._cache),
                "max_size": self._cache_max,
                "hits": self._cache_hits,
                "misses": self._cache_misses,
                "hit_rate": round(self._cache_hits / total, 3) if total > 0 else 0.0,
            }

    def _fallback_embed(self, texts: List[str]) -> np.ndarray:
        """Deterministic dense semantic vector with unigrams, bigrams, and character tri-grams."""
        import zlib
        import re
        vectors = []
        for text in texts:
            vec = np.zeros(self.dimension, dtype=np.float32)
            words = re.findall(r'\b\w+\b', text.lower())

            for i, word in enumerate(words):
                if len(word) > 1:
                    h = zlib.crc32(word.encode('utf-8')) % self.dimension
                    vec[h] += 1.0 / (1.0 + 0.1 * i)

                    if len(word) >= 3:
                        for ci in range(len(word) - 2):
                            trigram = word[ci:ci+3]
                            th = zlib.crc32(trigram.encode('utf-8')) % self.dimension
                            vec[th] += 0.35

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
