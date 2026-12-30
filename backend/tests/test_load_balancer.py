import threading
import time
from unittest.mock import MagicMock, patch

from app.core.config import settings
from app.rag.llm_providers import GeminiProvider, OllamaProvider
from app.rag.load_balancer import (
    AILoadBalancer,
    FairAIRequestQueue,
    gemini_balancer,
    ollama_balancer,
    parse_weighted_entries,
)


def test_strict_round_robin_distribution():
    lb = AILoadBalancer("test-rr", strategy="round_robin")
    lb.sync_nodes([
        ("node-1", "ollama", "http://n1", 1),
        ("node-2", "ollama", "http://n2", 1),
        ("node-3", "ollama", "http://n3", 1),
    ])

    picks = []
    for _ in range(9):
        n = lb.select_node()
        picks.append(n.node_id)
        lb.record_result(n, success=True, latency_ms=50.0)

    assert picks == ["node-1", "node-2", "node-3"] * 3


def test_smooth_weighted_round_robin_ratio():
    lb = AILoadBalancer("test-wrr", strategy="weighted_round_robin")
    lb.sync_nodes([
        ("heavy", "ollama", "http://n1", 3),
        ("light", "ollama", "http://n2", 1),
    ])

    counts = {"heavy": 0, "light": 0}
    for _ in range(12):
        n = lb.select_node()
        counts[n.node_id] += 1
        lb.record_result(n, success=True, latency_ms=40.0)

    assert counts["heavy"] == 9
    assert counts["light"] == 3


def test_least_connections_routes_to_idle_node():
    lb = AILoadBalancer("test-lc", strategy="least_connections")
    lb.sync_nodes([
        ("n1", "ollama", "http://n1", 1),
        ("n2", "ollama", "http://n2", 1),
    ])

    busy = lb.select_node()
    # Keep `busy` in-flight; next request MUST pick the other node
    idle = lb.select_node()
    assert busy.node_id != idle.node_id

    lb.record_result(busy, success=True, latency_ms=100.0)
    lb.record_result(idle, success=True, latency_ms=100.0)


def test_adaptive_latency_aware_prefers_faster_node():
    lb = AILoadBalancer("test-adaptive", strategy="adaptive")
    lb.sync_nodes([
        ("slow", "ollama", "http://slow", 1),
        ("fast", "ollama", "http://fast", 1),
    ])

    n1 = lb.select_node()
    lb.record_result(n1, success=True, latency_ms=2500.0)  # slow
    n2 = lb.select_node()
    lb.record_result(n2, success=True, latency_ms=80.0)  # fast

    chosen = lb.select_node()
    assert chosen.node_id == n2.node_id
    lb.record_result(chosen, success=True, latency_ms=80.0)


def test_circuit_breaker_open_half_open_close():
    lb = AILoadBalancer("test-cb", strategy="round_robin", failure_threshold=2, cooldown_seconds=1.0)
    lb.sync_nodes([
        ("bad", "gemini", "k1", 1),
        ("good", "gemini", "k2", 1),
    ])

    # Trip circuit on `bad`
    for _ in range(2):
        n = lb.select_node(exclude_ids={"good"})
        lb.record_result(n, success=False, latency_ms=50.0, error="HTTP 503")

    stats = {item["node_id"]: item for item in lb.stats()["nodes"]}
    assert stats["bad"]["circuit_state"] == "open"

    # While open, traffic routes strictly to `good`
    for _ in range(4):
        pick = lb.select_node()
        assert pick.node_id == "good"
        lb.record_result(pick, success=True, latency_ms=40.0)

    # Wait for cooldown -> half-open probe succeeds -> closes circuit
    time.sleep(1.05)
    probe = lb.select_node(exclude_ids={"good"})
    assert probe.node_id == "bad"
    assert probe.circuit_state == "half_open"
    lb.record_result(probe, success=True, latency_ms=40.0)
    assert probe.circuit_state == "closed"


def test_fair_per_user_round_robin_queue_prevents_starvation():
    queue = FairAIRequestQueue(max_concurrent=1, max_queue_size=20)
    dispatch_order = []
    order_lock = threading.Lock()

    # Hold the sole slot so subsequent requests enqueue
    ok, reason = queue.acquire("holder")
    assert ok and reason == "immediate"

    def submit(user_key: str, label: str):
        got, _ = queue.acquire(user_key, timeout_seconds=5.0)
        assert got
        with order_lock:
            dispatch_order.append(label)
        time.sleep(0.01)
        queue.release()

    # User A floods 3 requests, then User B submits 1
    threads = [
        threading.Thread(target=submit, args=("user-A", "A1")),
        threading.Thread(target=submit, args=("user-A", "A2")),
        threading.Thread(target=submit, args=("user-A", "A3")),
        threading.Thread(target=submit, args=("user-B", "B1")),
    ]
    for t in threads[:3]:
        t.start()
        time.sleep(0.02)
    threads[3].start()
    time.sleep(0.05)

    # Release holder -> Round-Robin dispatch MUST interleave B1 right after A1 (not starved behind A2 & A3!)
    queue.release()
    for t in threads:
        t.join(timeout=5.0)

    assert dispatch_order[0] == "A1"
    assert dispatch_order[1] == "B1"
    assert set(dispatch_order[2:]) == {"A2", "A3"}


def test_gemini_multi_key_round_robin_and_429_failover(monkeypatch):
    gemini_balancer.reset()
    monkeypatch.setattr(settings, "GEMINI_API_KEYS", "secret-key-alpha,secret-key-beta")
    monkeypatch.setattr(settings, "LLM_LB_STRATEGY", "round_robin")

    provider = GeminiProvider()
    rate_limited = MagicMock(status_code=429, text="RESOURCE_EXHAUSTED")
    ok_resp = MagicMock(status_code=200)
    ok_resp.json.return_value = {
        "candidates": [{"content": {"parts": [{"text": "Recovered on key 2"}]}}]
    }

    with patch("requests.post", side_effect=[rate_limited, ok_resp]) as mock_post:
        ans, _, model = provider.generate(prompt="Explain paging", model_name="gemini-1.5-flash")
        assert ans == "Recovered on key 2"
        assert model == "gemini-1.5-flash"
        assert mock_post.call_count == 2
        k1 = mock_post.call_args_list[0][1]["headers"]["x-goog-api-key"]
        k2 = mock_post.call_args_list[1][1]["headers"]["x-goog-api-key"]
        assert k1 != k2

    # Ensure raw API keys NEVER leak in telemetry output
    dumped = str(gemini_balancer.stats())
    assert "secret-key-alpha" not in dumped
    assert "secret-key-beta" not in dumped
    gemini_balancer.reset()


def test_ollama_multi_node_failover(monkeypatch):
    ollama_balancer.reset()
    monkeypatch.setattr(settings, "OLLAMA_BASE_URLS", "http://bad-node:11434,http://good-node:11434")
    monkeypatch.setattr(settings, "LLM_LB_STRATEGY", "round_robin")

    provider = OllamaProvider()
    ok_resp = MagicMock(status_code=200)
    ok_resp.json.return_value = {"response": "Answer from healthy node"}

    def fake_post(url, **kwargs):
        if "bad-node" in url:
            raise ConnectionError("node down")
        return ok_resp

    with patch("app.rag.llm_providers._http_post", side_effect=fake_post), \
         patch("app.rag.llm_providers.OllamaProvider.resolve_installed_model", return_value=("llama3.2", ["llama3.2"])):
        ans, _, model = provider.generate(prompt="Explain deadlock", model_name="llama3.2")
        assert ans == "Answer from healthy node"
        assert model == "llama3.2"
    ollama_balancer.reset()


def test_metrics_exposes_ai_load_balancer_without_secrets(client, monkeypatch):
    gemini_balancer.reset()
    monkeypatch.setattr(settings, "GEMINI_API_KEYS", "top-secret-gemini-1,top-secret-gemini-2")
    GeminiProvider()._sync_key_pool()

    resp = client.get("/api/metrics")
    assert resp.status_code == 200
    body = resp.json()
    assert "ai_load_balancer" in body
    assert body["ai_load_balancer"]["gemini_pool"]["total_nodes"] == 2
    assert "fair_queue" in body["ai_load_balancer"]
    raw = resp.text
    assert "top-secret-gemini-1" not in raw
    assert "top-secret-gemini-2" not in raw
    gemini_balancer.reset()


def test_parse_weighted_entries():
    entries = parse_weighted_entries("http://a:11434|3, http://b:11434|1", "", "ollama", "node")
    assert entries == [
        ("node-1", "ollama", "http://a:11434", 3),
        ("node-2", "ollama", "http://b:11434", 1),
    ]
