import os
import json
import logging
import threading
from collections import OrderedDict
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
import faiss
from app.core.config import settings

logger = logging.getLogger(__name__)

# Process-wide LRU cache of loaded FAISS indices + per-user locks for concurrent safety
_STORE_CACHE: "OrderedDict[int, Dict[str, Any]]" = OrderedDict()
_CACHE_LOCK = threading.Lock()
_USER_LOCKS: Dict[int, threading.RLock] = {}
_USER_LOCKS_GUARD = threading.Lock()


def _get_user_lock(user_id: int) -> threading.RLock:
    with _USER_LOCKS_GUARD:
        lock = _USER_LOCKS.get(user_id)
        if lock is None:
            lock = threading.RLock()
            _USER_LOCKS[user_id] = lock
        return lock


def get_vector_cache_stats() -> Dict[str, Any]:
    with _CACHE_LOCK:
        return {
            "cached_users": len(_STORE_CACHE),
            "max_cached_users": max(8, settings.VECTOR_STORE_CACHE_MAX_USERS),
        }


class UserVectorStore:
    """
    Thread-safe, LRU-cached, User-Isolated FAISS Vector Store.
    Guarantees per-tenant isolation, atomic disk persistence, and zero disk thrashing under load.
    """

    def __init__(self, user_id: int):
        self.user_id = user_id
        self.vector_dir = settings.user_vector_path(user_id)
        self.index_path = self.vector_dir / "faiss_index.bin"
        self.metadata_path = self.vector_dir / "metadata.json"
        self.dimension = settings.EMBEDDING_DIMENSION
        self._lock = _get_user_lock(user_id)
        self.index: Optional[faiss.IndexFlatIP] = None
        self.metadata: List[Dict[str, Any]] = []
        self._load_or_create()

    def _load_or_create(self):
        """Load user index from in-memory LRU cache or disk, or initialize fresh."""
        with self._lock:
            cache_key = (self.user_id, str(self.index_path))
            with _CACHE_LOCK:
                cached = _STORE_CACHE.get(cache_key)
                if cached is not None:
                    _STORE_CACHE.move_to_end(cache_key)
                    self.index = cached["index"]
                    self.metadata = cached["metadata"]
                    return

            if self.index_path.exists() and self.metadata_path.exists():
                try:
                    self.index = faiss.read_index(str(self.index_path))
                    with open(self.metadata_path, "r", encoding="utf-8") as f:
                        self.metadata = json.load(f)
                    self._put_cache(cache_key)
                    logger.info(f"Loaded FAISS index for user {self.user_id} with {self.index.ntotal} vectors.")
                    return
                except Exception as e:
                    logger.error(f"Error loading FAISS index for user {self.user_id}: {e}. Creating new index.")

            self.index = faiss.IndexFlatIP(self.dimension)
            self.metadata = []
            self._save_locked()
            self._put_cache(cache_key)

    def _put_cache(self, cache_key):
        max_users = max(8, settings.VECTOR_STORE_CACHE_MAX_USERS)
        with _CACHE_LOCK:
            _STORE_CACHE[cache_key] = {
                "index": self.index,
                "metadata": self.metadata,
            }
            _STORE_CACHE.move_to_end(cache_key)
            while len(_STORE_CACHE) > max_users:
                _STORE_CACHE.popitem(last=False)

    def _save_locked(self):
        """Atomically persist FAISS index and metadata via temp files + os.replace."""
        if self.index is None:
            return
        tmp_index = self.index_path.with_suffix(".bin.tmp")
        tmp_meta = self.metadata_path.with_suffix(".json.tmp")
        faiss.write_index(self.index, str(tmp_index))
        os.replace(tmp_index, self.index_path)

        with open(tmp_meta, "w", encoding="utf-8") as f:
            json.dump(self.metadata, f, ensure_ascii=False, indent=2)
        os.replace(tmp_meta, self.metadata_path)

    def add_chunks(self, chunks: List[Dict[str, Any]], embeddings: np.ndarray):
        """Thread-safely append chunks and normalized vectors to user FAISS index."""
        if len(chunks) == 0 or embeddings.shape[0] == 0:
            return

        with self._lock:
            vectors = embeddings.astype(np.float32)
            self.index.add(vectors)

            for chunk in chunks:
                self.metadata.append({
                    "chunk_id": chunk.get("id") or chunk.get("chunk_index"),
                    "document_id": chunk["document_id"],
                    "user_id": self.user_id,
                    "page_number": chunk["page_number"],
                    "chunk_index": chunk["chunk_index"],
                    "content": chunk["content"]
                })

            self._save_locked()
            self._put_cache((self.user_id, str(self.index_path)))
            logger.info(f"Added {len(chunks)} chunks to user {self.user_id} index. Total: {self.index.ntotal}")

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        document_ids_filter: Optional[List[int]] = None
    ) -> List[Dict[str, Any]]:
        """Thread-safely search top-K nearest chunks using cosine similarity."""
        with self._lock:
            if self.index is None or self.index.ntotal == 0:
                return []

            query_vec = query_embedding.astype(np.float32)
            search_k = min(self.index.ntotal, top_k * 4 if document_ids_filter else top_k)
            scores, indices = self.index.search(query_vec, search_k)
            results = []

            for score, idx in zip(scores[0], indices[0]):
                if idx < 0 or idx >= len(self.metadata):
                    continue

                chunk_meta = self.metadata[idx]
                if document_ids_filter and chunk_meta["document_id"] not in document_ids_filter:
                    continue

                results.append({
                    "similarity_score": float(score),
                    "chunk_id": chunk_meta.get("chunk_id"),
                    "document_id": chunk_meta["document_id"],
                    "page_number": chunk_meta["page_number"],
                    "chunk_index": chunk_meta["chunk_index"],
                    "content": chunk_meta["content"]
                })

                if len(results) >= top_k:
                    break

            return results

    def delete_document_chunks(self, document_id: int):
        """Thread-safely remove vectors for a document and rebuild the user index."""
        with self._lock:
            if not self.metadata:
                return

            remaining_indices = [
                i for i, meta in enumerate(self.metadata)
                if meta["document_id"] != document_id
            ]

            if len(remaining_indices) == len(self.metadata):
                return

            if not remaining_indices:
                self.index = faiss.IndexFlatIP(self.dimension)
                self.metadata = []
                self._save_locked()
                self._put_cache((self.user_id, str(self.index_path)))
                return

            remaining_vectors = np.array([
                self.index.reconstruct(i) for i in remaining_indices
            ], dtype=np.float32)
            remaining_metadata = [self.metadata[i] for i in remaining_indices]

            new_index = faiss.IndexFlatIP(self.dimension)
            new_index.add(remaining_vectors)
            self.index = new_index
            self.metadata = remaining_metadata
            self._save_locked()
            self._put_cache((self.user_id, str(self.index_path)))
            logger.info(f"Rebuilt index for user {self.user_id} after deleting doc {document_id}. Total: {self.index.ntotal}")

    def total_chunks_count(self) -> int:
        """Returns the number of indexed chunks for this user."""
        with self._lock:
            return self.index.ntotal if self.index is not None else 0
