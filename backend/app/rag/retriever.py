import logging
import re
from typing import List, Dict, Any, Optional, Tuple
from sqlalchemy.orm import Session
from app.rag.embeddings import embedding_service
from app.rag.vector_store import UserVectorStore
from app.database.models import Document
from app.schemas.chat import SourceCitation

logger = logging.getLogger(__name__)

_STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "can", "do", "does",
    "explain", "for", "from", "give", "how", "i", "in", "is", "it", "me",
    "my", "of", "on", "or", "please", "tell", "that", "the", "this", "to",
    "what", "when", "where", "which", "who", "why", "with", "about", "define",
    "describe", "list", "show", "write", "summary", "summarize", "detail",
    "detailed", "simple", "technical", "interview", "notes", "document", "pdf",
}

_SUMMARY_HINTS = {
    "summary", "summarize", "overview", "topics", "contents", "outline",
    "highlights", "key points", "takeaways", "about this", "main idea",
}


def _extract_keywords(text: str) -> set:
    tokens = re.findall(r"[a-zA-Z0-9_+#.-]{2,}", text.lower())
    return {t for t in tokens if t not in _STOPWORDS and len(t) >= 2}


def _lexical_overlap(query_keywords: set, content: str) -> float:
    if not query_keywords:
        return 0.0
    content_lower = content.lower()
    content_tokens = set(re.findall(r"[a-zA-Z0-9_+#.-]{2,}", content_lower))
    exact_hits = sum(1 for kw in query_keywords if kw in content_tokens or kw in content_lower)
    return exact_hits / len(query_keywords)


class SemanticRetriever:
    """
    Hybrid retriever orchestrating vector similarity search, backend-aware threshold calibration,
    lexical keyword boosting (critical for lightweight 384-dim vectors on Render 512 MB),
    and strict anti-hallucination gating for out-of-scope questions.
    """

    @staticmethod
    def _effective_threshold(configured_threshold: float, backend_mode: str) -> float:
        """
        Calibrate similarity threshold to the active embedding model's cosine distribution.
        - Dense SentenceTransformer vectors typically score 0.40–0.85 for relevant passages.
        - Lightweight hashed n-gram/trigram vectors typically score 0.15–0.45 for relevant passages.
        """
        if backend_mode == "lightweight":
            # Map a typical 0.55 user setting down to ~0.18 while respecting stricter/looser user tuning
            return max(0.10, min(0.28, configured_threshold * 0.33))
        return max(0.15, min(0.85, configured_threshold))

    @staticmethod
    def retrieve(
        query: str,
        user_id: int,
        db: Session,
        selected_document_ids: Optional[List[int]] = None,
        top_k: int = 5,
        similarity_threshold: float = 0.35
    ) -> Tuple[List[Dict[str, Any]], List[SourceCitation], float]:
        """
        Retrieves relevant chunks and builds source citations.
        Returns:
            Tuple of:
            - filtered_chunks: List of chunk dicts
            - citations: List of SourceCitation objects
            - top_similarity: Highest similarity score achieved
        """
        query_embedding = embedding_service.embed_query(query)
        backend_mode = embedding_service.get_cache_stats().get("backend_mode", "uninitialized")
        eff_threshold = SemanticRetriever._effective_threshold(similarity_threshold, backend_mode)

        vector_store = UserVectorStore(user_id)
        # Retrieve extra candidates for hybrid reranking when using lightweight vectors
        candidate_k = max(top_k, top_k * 3) if backend_mode == "lightweight" else top_k
        raw_results = vector_store.search(
            query_embedding=query_embedding,
            top_k=candidate_k,
            document_ids_filter=selected_document_ids
        )

        if not raw_results:
            return [], [], 0.0

        query_lower = query.lower()
        query_keywords = _extract_keywords(query)
        is_summary_request = bool(selected_document_ids) and any(h in query_lower for h in _SUMMARY_HINTS)

        # Compute hybrid score (vector cosine + lexical keyword overlap boost)
        scored_results = []
        top_similarity = 0.0
        for r in raw_results:
            vec_score = float(r["similarity_score"])
            lex_score = _lexical_overlap(query_keywords, r.get("content", ""))
            # Boost matches that share meaningful domain keywords while preserving vector similarity order
            hybrid_score = vec_score + (0.25 * lex_score if backend_mode == "lightweight" else 0.12 * lex_score)
            hybrid_score = min(1.0, hybrid_score)
            top_similarity = max(top_similarity, vec_score)
            scored_results.append((hybrid_score, vec_score, lex_score, r))

        # Rerank by hybrid score descending
        scored_results.sort(key=lambda item: item[0], reverse=True)

        # Filter relevant chunks
        accepted = []
        for hybrid_score, vec_score, lex_score, r in scored_results:
            passes_vector = vec_score >= eff_threshold
            passes_hybrid = (lex_score >= 0.34 and hybrid_score >= max(eff_threshold, 0.20))
            passes_summary = is_summary_request and vec_score >= 0.05

            if passes_vector or passes_hybrid or passes_summary:
                accepted.append((hybrid_score, vec_score, r))
            if len(accepted) >= top_k:
                break

        # If a user asks a summary question on explicitly selected docs and nothing met threshold, return top chunks
        if not accepted and is_summary_request:
            accepted = [(hs, vs, r) for hs, vs, _, r in scored_results[:top_k]]

        if not accepted:
            return [], [], round(top_similarity, 3)

        doc_ids = list({r["document_id"] for _, _, r in accepted})
        docs = db.query(Document).filter(Document.id.in_(doc_ids), Document.user_id == user_id).all()
        doc_map = {d.id: d.filename for d in docs}

        filtered_chunks = []
        citations = []
        best_display_score = top_similarity

        for hybrid_score, vec_score, r in accepted:
            display_score = round(max(vec_score, hybrid_score), 3)
            best_display_score = max(best_display_score, display_score)
            doc_name = doc_map.get(r["document_id"], f"Document #{r['document_id']}")
            chunk_copy = dict(r)
            chunk_copy["document_name"] = doc_name
            chunk_copy["similarity_score"] = display_score
            filtered_chunks.append(chunk_copy)

            citations.append(SourceCitation(
                document_id=r["document_id"],
                document_name=doc_name,
                page_number=r["page_number"],
                similarity_score=display_score,
                chunk_id=r["chunk_id"],
                snippet=r["content"][:200] + ("..." if len(r["content"]) > 200 else "")
            ))

        return filtered_chunks, citations, round(best_display_score, 3)
