"""
Concurrent HTTP load benchmark against a real local Uvicorn instance.
Measures RPS, p50/p95/p99 latencies, error rates, peak active concurrency,
DB pool metrics, and cache hit rates across multi-user bursts.
"""
import faiss  # Pre-import to avoid Windows DLL init order clash with pytest/torch
import json
import os
import statistics
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor, as_completed

import httpx

PORT = 8765
BASE_URL = f"http://127.0.0.1:{PORT}"


def wait_for_server(timeout_s: float = 20.0) -> None:
    deadline = time.time() + timeout_s
    while time.time() < deadline:
        try:
            r = httpx.get(f"{BASE_URL}/health", timeout=2.0)
            if r.status_code == 200:
                return
        except Exception:
            time.sleep(0.25)
    raise RuntimeError("Benchmark server did not become ready in time.")


def run_benchmark(client: httpx.Client, name: str, fn, total_requests: int, concurrency: int) -> dict:
    latencies_ms = []
    status_counts = {}
    errors = 0
    t0 = time.perf_counter()

    with ThreadPoolExecutor(max_workers=concurrency) as pool:
        futures = [pool.submit(fn, client, i) for i in range(total_requests)]
        for fut in as_completed(futures):
            try:
                status_code, elapsed_ms = fut.result()
                latencies_ms.append(elapsed_ms)
                status_counts[status_code] = status_counts.get(status_code, 0) + 1
                if status_code >= 500:
                    errors += 1
            except Exception:
                errors += 1

    wall_s = time.perf_counter() - t0
    latencies_ms.sort()
    n = len(latencies_ms)
    rps = round(total_requests / wall_s, 1) if wall_s > 0 else 0.0
    result = {
        "scenario": name,
        "total_requests": total_requests,
        "concurrency": concurrency,
        "duration_s": round(wall_s, 2),
        "rps": rps,
        "error_count": errors,
        "error_rate_pct": round((errors / total_requests) * 100, 2),
        "status_counts": status_counts,
        "latency_ms": {
            "min": round(latencies_ms[0], 2) if n else 0.0,
            "avg": round(statistics.mean(latencies_ms), 2) if n else 0.0,
            "p50": round(latencies_ms[int(n * 0.50)], 2) if n else 0.0,
            "p95": round(latencies_ms[min(n - 1, int(n * 0.95))], 2) if n else 0.0,
            "p99": round(latencies_ms[min(n - 1, int(n * 0.99))], 2) if n else 0.0,
            "max": round(latencies_ms[-1], 2) if n else 0.0,
        },
    }
    return result


def main():
    with tempfile.TemporaryDirectory() as tmpdir:
        db_path = os.path.join(tmpdir, "bench.db").replace("\\", "/")
        env = os.environ.copy()
        env["DATABASE_URL"] = f"sqlite:///{db_path}"
        env["DATA_DIR"] = tmpdir
        env["ENVIRONMENT"] = "development"
        # Raise limits so we measure raw throughput first, then test rate limiter separately
        env["RATE_LIMIT_REQUESTS_PER_MINUTE"] = "50000"
        env["RATE_LIMIT_AUTH_PER_MINUTE"] = "5000"
        env["RATE_LIMIT_CHAT_PER_MINUTE"] = "5000"
        env["MAX_CONCURRENT_REQUESTS"] = "200"
        env["PROVIDER_HEALTH_CACHE_TTL_SECONDS"] = "30"
        env["GEMINI_API_KEY"] = ""
        env["HF_HUB_OFFLINE"] = "1"

        proc = subprocess.Popen(
            [
                sys.executable, "-m", "uvicorn", "app.main:app",
                "--host", "127.0.0.1",
                "--port", str(PORT),
                "--log-level", "warning",
            ],
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
        )
        try:
            wait_for_server()

            limits = httpx.Limits(max_connections=100, max_keepalive_connections=50)
            with httpx.Client(base_url=BASE_URL, timeout=15.0, limits=limits) as client:
                # Seed a real authenticated user + conversation history
                reg = client.post("/api/auth/register", json={
                    "name": "Load Tester",
                    "email": "load_tester@example.com",
                    "password": "StrongPassword1!",
                    "remember_me": True,
                })
                assert reg.status_code == 201, f"Seed register failed: {reg.text}"
                token = reg.json()["access_token"]
                auth_headers = {"Authorization": f"Bearer {token}"}

                def get_health(c, _):
                    t = time.perf_counter()
                    r = c.get("/health")
                    return r.status_code, (time.perf_counter() - t) * 1000

                def get_me(c, _):
                    t = time.perf_counter()
                    r = c.get("/api/auth/me", headers=auth_headers)
                    return r.status_code, (time.perf_counter() - t) * 1000

                def get_history(c, _):
                    t = time.perf_counter()
                    r = c.get("/api/chat/history", headers=auth_headers)
                    return r.status_code, (time.perf_counter() - t) * 1000

                def get_dashboard(c, _):
                    t = time.perf_counter()
                    r = c.get("/api/dashboard/stats", headers=auth_headers)
                    return r.status_code, (time.perf_counter() - t) * 1000

                def get_ai_status(c, _):
                    t = time.perf_counter()
                    r = c.get("/api/ai/status", headers=auth_headers)
                    return r.status_code, (time.perf_counter() - t) * 1000

                results = [
                    run_benchmark(client, "GET /health (DB SELECT 1)", get_health, total_requests=300, concurrency=30),
                    run_benchmark(client, "GET /api/auth/me (JWT + DB user)", get_me, total_requests=300, concurrency=30),
                    run_benchmark(client, "GET /api/chat/history (O(1) SQL agg)", get_history, total_requests=200, concurrency=25),
                    run_benchmark(client, "GET /api/dashboard/stats (FAISS + cached AI)", get_dashboard, total_requests=150, concurrency=20),
                    run_benchmark(client, "GET /api/ai/status (TTL-cached dual LLM)", get_ai_status, total_requests=150, concurrency=20),
                ]

                metrics_snapshot = client.get("/api/metrics").json()
                report = {
                    "benchmarks": results,
                    "server_metrics": metrics_snapshot,
                }
                print(json.dumps(report, indent=2))
        finally:
            proc.terminate()
            try:
                proc.wait(timeout=5)
            except Exception:
                proc.kill()


if __name__ == "__main__":
    main()
