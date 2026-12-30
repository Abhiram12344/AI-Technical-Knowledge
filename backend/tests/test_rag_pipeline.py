# pyrefly: ignore [missing-import]
import pytest
# pyrefly: ignore [missing-import]
import numpy as np
from app.rag.chunker import PageAwareChunker
from app.rag.embeddings import embedding_service
from app.rag.vector_store import UserVectorStore

def test_page_aware_chunking():
    pages = [
        {
            "page_number": 1,
            "text": "Deadlock in operating systems occurs when four conditions are met: mutual exclusion, hold and wait, no preemption, and circular wait."
        },
        {
            "page_number": 2,
            "text": "Database ACID properties stand for Atomicity, Consistency, Isolation, and Durability."
        }
    ]

    chunker = PageAwareChunker(chunk_size=100, chunk_overlap=20)
    chunks = chunker.chunk_document(pages, document_id=1, user_id=99)

    assert len(chunks) >= 2
    assert chunks[0]["page_number"] == 1
    assert chunks[0]["document_id"] == 1
    assert chunks[0]["user_id"] == 99
    assert any(c["page_number"] == 2 for c in chunks)

def test_embeddings_and_faiss_search(tmp_path, monkeypatch):
    # Test vector store with user isolation
    user_id = 101
    vector_store = UserVectorStore(user_id)

    sample_chunks = [
        {
            "id": 1,
            "document_id": 10,
            "user_id": user_id,
            "page_number": 1,
            "chunk_index": 0,
            "content": "Deadlock conditions: mutual exclusion, hold and wait, no preemption, circular wait."
        },
        {
            "id": 2,
            "document_id": 20,
            "user_id": user_id,
            "page_number": 1,
            "chunk_index": 0,
            "content": "TCP three-way handshake establishes a reliable transport connection."
        }
    ]

    texts = [c["content"] for c in sample_chunks]
    embeddings = embedding_service.embed_documents(texts)
    assert embeddings.shape == (2, 384)

    vector_store.add_chunks(sample_chunks, embeddings)
    assert vector_store.total_chunks_count() >= 2

    # Query search
    q_vec = embedding_service.embed_query("deadlock circular wait")
    results = vector_store.search(q_vec, top_k=2)

    assert len(results) >= 1
    assert results[0]["document_id"] == 10
