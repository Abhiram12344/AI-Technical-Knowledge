import os
import json
import logging
import numpy as np
from pathlib import Path
from typing import List, Dict, Any, Optional
import faiss
from app.core.config import settings

logger = logging.getLogger(__name__)

class UserVectorStore:
    """
    User-Isolated FAISS Vector Store.
    Guarantees that each user has their own FAISS index and metadata storage,
    preventing any cross-tenant data leakage.
    """

    def __init__(self, user_id: int):
        self.user_id = user_id
        self.vector_dir = settings.user_vector_path(user_id)
        self.index_path = self.vector_dir / "faiss_index.bin"
        self.metadata_path = self.vector_dir / "metadata.json"
        self.dimension = settings.EMBEDDING_DIMENSION
        self.index: Optional[faiss.IndexFlatIP] = None
        self.metadata: List[Dict[str, Any]] = []
        self._load_or_create()

    def _load_or_create(self):
        """Load existing user index and metadata from disk, or initialize fresh."""
        if self.index_path.exists() and self.metadata_path.exists():
            try:
                self.index = faiss.read_index(str(self.index_path))
                with open(self.metadata_path, "r", encoding="utf-8") as f:
                    self.metadata = json.load(f)
                logger.info(f"Loaded FAISS index for user {self.user_id} with {self.index.ntotal} vectors.")
                return
            except Exception as e:
                logger.error(f"Error loading FAISS index for user {self.user_id}: {e}. Creating new index.")

        # Initialize new Inner Product (Cosine similarity for L2-normalized vectors)
        self.index = faiss.IndexFlatIP(self.dimension)
        self.metadata = []
        self._save()

    def _save(self):
        """Save FAISS index and metadata to user directory."""
        if self.index is not None:
            faiss.write_index(self.index, str(self.index_path))
            with open(self.metadata_path, "w", encoding="utf-8") as f:
                json.dump(self.metadata, f, ensure_ascii=False, indent=2)

    def add_chunks(self, chunks: List[Dict[str, Any]], embeddings: np.ndarray):
        """
        Add chunks and their normalized embedding vectors to user FAISS index.
        """
        if len(chunks) == 0 or embeddings.shape[0] == 0:
            return

        # Ensure float32 array
        vectors = embeddings.astype(np.float32)
        
        # Add to FAISS index
        self.index.add(vectors)
        
        # Append metadata
        for chunk in chunks:
            self.metadata.append({
                "chunk_id": chunk.get("id") or chunk.get("chunk_index"),
                "document_id": chunk["document_id"],
                "user_id": self.user_id,
                "page_number": chunk["page_number"],
                "chunk_index": chunk["chunk_index"],
                "content": chunk["content"]
            })

        self._save()
        logger.info(f"Added {len(chunks)} chunks to user {self.user_id} index. Total: {self.index.ntotal}")

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 5,
        document_ids_filter: Optional[List[int]] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for top-K nearest chunks using cosine similarity.
        Optionally filter by a set of selected document IDs.
        """
        if self.index is None or self.index.ntotal == 0:
            return []

        # Ensure query is float32
        query_vec = query_embedding.astype(np.float32)
        
        # If filtering is requested, retrieve more candidates then filter
        search_k = min(self.index.ntotal, top_k * 4 if document_ids_filter else top_k)
        
        scores, indices = self.index.search(query_vec, search_k)
        results = []

        scores_row = scores[0]
        indices_row = indices[0]

        for score, idx in zip(scores_row, indices_row):
            if idx < 0 or idx >= len(self.metadata):
                continue
            
            chunk_meta = self.metadata[idx]
            
            # Apply document filtering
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
        """
        Remove all vectors for a specific document and rebuild the user's FAISS index.
        """
        if not self.metadata:
            return

        # Filter out chunks of this document
        remaining_indices = [
            i for i, meta in enumerate(self.metadata)
            if meta["document_id"] != document_id
        ]

        if len(remaining_indices) == len(self.metadata):
            return  # Nothing to delete

        if not remaining_indices:
            # All chunks deleted, reset index
            self.index = faiss.IndexFlatIP(self.dimension)
            self.metadata = []
            self._save()
            return

        # Reconstruct remaining vectors from current index
        remaining_vectors = np.array([
            self.index.reconstruct(i) for i in remaining_indices
        ], dtype=np.float32)

        remaining_metadata = [self.metadata[i] for i in remaining_indices]

        # Rebuild index
        new_index = faiss.IndexFlatIP(self.dimension)
        new_index.add(remaining_vectors)
        self.index = new_index
        self.metadata = remaining_metadata
        self._save()
        logger.info(f"Rebuilt index for user {self.user_id} after deleting doc {document_id}. Total: {self.index.ntotal}")

    def total_chunks_count(self) -> int:
        """Returns the number of indexed chunks for this user."""
        return self.index.ntotal if self.index is not None else 0
