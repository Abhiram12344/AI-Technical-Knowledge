import logging
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from app.rag.embeddings import embedding_service
from app.rag.vector_store import UserVectorStore
from app.database.models import Document
from app.schemas.chat import SourceCitation

logger = logging.getLogger(__name__)

class SemanticRetriever:
    """Orchestrates query vectorization, user FAISS search, filtering, and citation enrichment."""

    @staticmethod
    def retrieve(
        query: str,
        user_id: int,
        db: Session,
        selected_document_ids: Optional[List[int]] = None,
        top_k: int = 5,
        similarity_threshold: float = 0.55
    ) -> Tuple[List[Dict[str, Any]], List[SourceCitation], float]:
        """
        Retrieves relevant chunks and builds source citations.
        Returns:
            Tuple of:
            - filtered_chunks: List of chunk dicts
            - citations: List of SourceCitation objects
            - top_similarity: Highest similarity score achieved
        """
        # Generate query vector
        query_embedding = embedding_service.embed_query(query)

        # Query user's isolated FAISS index
        vector_store = UserVectorStore(user_id)
        raw_results = vector_store.search(
            query_embedding=query_embedding,
            top_k=top_k,
            document_ids_filter=selected_document_ids
        )

        if not raw_results:
            return [], [], 0.0

        # Load document map for human-readable filenames
        doc_ids = list({r["document_id"] for r in raw_results})
        docs = db.query(Document).filter(Document.id.in_(doc_ids), Document.user_id == user_id).all()
        doc_map = {d.id: d.filename for d in docs}

        filtered_chunks = []
        citations = []
        top_similarity = 0.0

        for r in raw_results:
            score = r["similarity_score"]
            top_similarity = max(top_similarity, score)

            # Apply similarity threshold
            if score >= similarity_threshold:
                doc_name = doc_map.get(r["document_id"], f"Document #{r['document_id']}")
                r["document_name"] = doc_name
                filtered_chunks.append(r)

                citations.append(SourceCitation(
                    document_id=r["document_id"],
                    document_name=doc_name,
                    page_number=r["page_number"],
                    similarity_score=round(score, 3),
                    chunk_id=r["chunk_id"],
                    snippet=r["content"][:200] + ("..." if len(r["content"]) > 200 else "")
                ))

        return filtered_chunks, citations, top_similarity
