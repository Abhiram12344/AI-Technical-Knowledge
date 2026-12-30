from app.core.config import settings
from app.database.models import Document, DocumentStatus, User
from app.rag.embeddings import embedding_service
from app.rag.retriever import SemanticRetriever
from app.rag.vector_store import UserVectorStore


def test_hybrid_retriever_matches_lightweight_and_rejects_unrelated(db_session, tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DATA_DIR", str(tmp_path))
    monkeypatch.setattr(embedding_service, "_model", "fallback")

    user = User(name="RAG Tester", email="rag_hybrid@example.com", password_hash="hashed")
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)

    doc = Document(
        user_id=user.id,
        filename="FastAPI_Interview_Questions.pdf",
        file_path=str(tmp_path / "FastAPI_Interview_Questions.pdf"),
        status=DocumentStatus.INDEXED,
        page_count=2,
        chunk_count=2,
    )
    db_session.add(doc)
    db_session.commit()
    db_session.refresh(doc)

    chunks = [
        {
            "id": 1,
            "document_id": doc.id,
            "user_id": user.id,
            "page_number": 1,
            "chunk_index": 0,
            "content": "FastAPI is a modern high-performance Python web framework using Pydantic validation, async/await, and dependency injection with Depends().",
        },
        {
            "id": 2,
            "document_id": doc.id,
            "user_id": user.id,
            "page_number": 2,
            "chunk_index": 1,
            "content": "Uvicorn is an ASGI server that runs FastAPI applications with high concurrency and automatic OpenAPI docs at /docs.",
        },
    ]

    vecs = embedding_service.embed_documents([c["content"] for c in chunks])
    store = UserVectorStore(user.id)
    store.add_chunks(chunks, vecs)

    # 1. Even with OLD 0.55 user threshold, real FastAPI question MUST retrieve grounded chunks!
    hits, citations, top_score = SemanticRetriever.retrieve(
        query="What is dependency injection in FastAPI?",
        user_id=user.id,
        db=db_session,
        selected_document_ids=[doc.id],
        top_k=5,
        similarity_threshold=0.55,
    )
    assert len(hits) >= 1
    assert hits[0]["page_number"] == 1
    assert citations[0].document_name == "FastAPI_Interview_Questions.pdf"
    assert top_score >= 0.30

    # 2. Summary request on explicitly selected doc returns chunks
    sum_hits, _, _ = SemanticRetriever.retrieve(
        query="Give me a summary of this document",
        user_id=user.id,
        db=db_session,
        selected_document_ids=[doc.id],
        top_k=5,
        similarity_threshold=0.55,
    )
    assert len(sum_hits) >= 1

    # 3. Completely unrelated question must still be rejected by anti-hallucination guardrail
    bad_hits, bad_citations, _ = SemanticRetriever.retrieve(
        query="recipe for chocolate cake baking oven",
        user_id=user.id,
        db=db_session,
        selected_document_ids=[doc.id],
        top_k=5,
        similarity_threshold=0.55,
    )
    assert len(bad_hits) == 0
    assert len(bad_citations) == 0
