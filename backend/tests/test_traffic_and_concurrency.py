import threading
from unittest.mock import MagicMock, patch

from app.core.config import settings
from app.core.traffic import rate_limiter, telemetry
from app.rag.embeddings import embedding_service
from app.rag.llm_providers import OllamaProvider, clear_health_cache
from app.rag.vector_store import UserVectorStore


def test_rate_limiter_enforces_429(client, monkeypatch):
    monkeypatch.setattr(settings, "RATE_LIMIT_ENABLED", True)
    monkeypatch.setattr(settings, "RATE_LIMIT_AUTH_PER_MINUTE", 3)
    rate_limiter.reset()

    for i in range(3):
        resp = client.post("/api/auth/login", json={
            "email": "ratelimit@example.com",
            "password": "WrongPassword1!",
        })
        assert resp.status_code == 401
        assert resp.headers.get("X-RateLimit-Limit") == "3"
        assert resp.headers.get("X-Request-ID")
        assert resp.headers.get("X-Process-Time-Ms")

    blocked = client.post("/api/auth/login", json={
        "email": "ratelimit@example.com",
        "password": "WrongPassword1!",
    })
    assert blocked.status_code == 429
    assert int(blocked.headers.get("Retry-After", "0")) >= 1
    assert blocked.headers.get("X-RateLimit-Remaining") == "0"


def test_metrics_endpoint_reports_telemetry_and_caches(client):
    telemetry.reset()
    rate_limiter.reset()

    client.get("/api/auth/me")  # 401 counted
    resp = client.get("/api/metrics")
    assert resp.status_code == 200
    data = resp.json()
    assert data["traffic"]["total_requests"] >= 1
    assert "latency_ms" in data["traffic"]
    assert "p95" in data["traffic"]["latency_ms"]
    assert "database_pool" in data
    assert "embedding_query_cache" in data["caches"]
    assert "vector_store_cache" in data["caches"]
    assert data["limits"]["max_concurrent_requests"] == settings.MAX_CONCURRENT_REQUESTS


def test_provider_health_ttl_cache_prevents_outbound_storm():
    import time
    clear_health_cache()
    provider = OllamaProvider()

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {"models": [{"name": "llama3.2:latest"}]}

    def slow_probe(*args, **kwargs):
        time.sleep(0.05)
        return mock_resp

    results = []
    results_lock = threading.Lock()

    with patch("app.rag.llm_providers._http_get", side_effect=slow_probe) as mock_get:
        def worker():
            res = provider.check_health(base_url="http://mock-ollama:11434", model_name="llama3.2")
            with results_lock:
                results.append(res)

        threads = [threading.Thread(target=worker) for _ in range(25)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(results) == 25
        assert all(r["connected"] is True for r in results)
        # 25 simultaneous cold-cache requests -> single-flight fires ONLY 1 outbound HTTP call
        assert mock_get.call_count == 1

    clear_health_cache()


def test_embedding_query_lru_cache_hit(monkeypatch):
    # Use deterministic fallback vectors so this unit test runs fast offline without downloading HuggingFace weights
    monkeypatch.setattr(embedding_service, "_model", "fallback")
    query = "what are the four conditions of deadlock unique cache key 9876"
    v1 = embedding_service.embed_query(query)
    hits_before = embedding_service.get_cache_stats()["hits"]
    v2 = embedding_service.embed_query(query)
    hits_after = embedding_service.get_cache_stats()["hits"]

    assert hits_after == hits_before + 1
    assert v1.shape == (1, 384)
    assert (v1 == v2).all()


def test_vector_store_thread_safe_concurrent_access(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, "DATA_DIR", str(tmp_path))
    user_id = 9999
    store = UserVectorStore(user_id)
    vec = embedding_service._fallback_embed(["operating system deadlock"])
    store.add_chunks(
        [{
            "id": 1,
            "document_id": 1,
            "user_id": user_id,
            "page_number": 1,
            "chunk_index": 0,
            "content": "Operating system deadlock conditions.",
        }],
        vec,
    )

    errors = []

    def reader():
        try:
            for _ in range(20):
                s = UserVectorStore(user_id)
                res = s.search(vec, top_k=1)
                assert len(res) == 1
        except Exception as exc:
            errors.append(exc)

    threads = [threading.Thread(target=reader) for _ in range(8)]
    for t in threads:
        t.start()
    for t in threads:
        t.join()

    assert not errors


def test_chat_history_aggregate_no_n_plus_1(client, monkeypatch):
    monkeypatch.setattr(embedding_service, "_model", "fallback")
    reg = client.post("/api/auth/register", json={
        "name": "History Tester",
        "email": "history_agg@example.com",
        "password": "Password123!",
    })
    assert reg.status_code == 201
    token = reg.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Create 3 conversations via ask (no docs -> fast guardrail response, zero LLM call)
    for i in range(3):
        r = client.post("/api/chat/ask", headers=headers, json={
            "question": f"Unique question number {i} with no docs?",
            "answer_style": "Simple",
        })
        assert r.status_code == 200

    hist = client.get("/api/chat/history", headers=headers)
    assert hist.status_code == 200
    items = hist.json()
    assert len(items) == 3
    for item in items:
        assert item["message_count"] == 2
        assert item["last_message_preview"] is not None


def test_embedding_auto_uses_lightweight_on_render(monkeypatch):
    monkeypatch.setenv("RENDER", "true")
    monkeypatch.setattr(settings, "EMBEDDING_BACKEND", "auto")
    monkeypatch.setattr(embedding_service, "_model", None)

    vecs = embedding_service.embed_documents(["Render free tier safe 384-dim embedding test"])
    assert vecs.shape == (1, 384)
    assert embedding_service._model == "fallback"
    assert embedding_service.get_cache_stats()["backend_mode"] == "lightweight"
