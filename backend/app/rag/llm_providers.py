import logging
import threading
import time
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry
from abc import ABC, abstractmethod
from typing import Dict, Any, Tuple, Optional, List
from app.core.config import settings
from app.rag.load_balancer import (
    gemini_balancer,
    ollama_balancer,
    parse_weighted_entries,
)

logger = logging.getLogger(__name__)

# Preserve reference so pooled session is used in production without breaking requests.post mocks in unit tests
_ORIGINAL_REQUESTS_POST = requests.post
_ORIGINAL_REQUESTS_GET = requests.get

# Shared pooled HTTP session for high-concurrency LLM API calls (TCP/TLS keep-alive reuse)
_HTTP_SESSION = requests.Session()
_HTTP_ADAPTER = HTTPAdapter(pool_connections=32, pool_maxsize=64, max_retries=0)
_HTTP_SESSION.mount("http://", _HTTP_ADAPTER)
_HTTP_SESSION.mount("https://", _HTTP_ADAPTER)

# Thread-safe TTL cache + per-key single-flight locks (eliminates cache stampede / thundering herd)
_HEALTH_CACHE: Dict[str, Tuple[float, Dict[str, Any]]] = {}
_HEALTH_CACHE_LOCK = threading.Lock()
_HEALTH_KEY_LOCKS: Dict[str, threading.Lock] = {}
_HEALTH_KEY_LOCKS_GUARD = threading.Lock()


def _get_health_key_lock(cache_key: str) -> threading.Lock:
    with _HEALTH_KEY_LOCKS_GUARD:
        lock = _HEALTH_KEY_LOCKS.get(cache_key)
        if lock is None:
            lock = threading.Lock()
            _HEALTH_KEY_LOCKS[cache_key] = lock
        return lock


def _http_post(url: str, **kwargs):
    if requests.post is not _ORIGINAL_REQUESTS_POST:
        return requests.post(url, **kwargs)
    return _HTTP_SESSION.post(url, **kwargs)


def _http_get(url: str, **kwargs):
    if requests.get is not _ORIGINAL_REQUESTS_GET:
        return requests.get(url, **kwargs)
    return _HTTP_SESSION.get(url, **kwargs)


def _get_cached_health(cache_key: str) -> Optional[Dict[str, Any]]:
    ttl = max(0, settings.PROVIDER_HEALTH_CACHE_TTL_SECONDS)
    if ttl <= 0:
        return None
    now = time.monotonic()
    with _HEALTH_CACHE_LOCK:
        entry = _HEALTH_CACHE.get(cache_key)
        if entry and (now - entry[0]) < ttl:
            return dict(entry[1])
    return None


def _set_cached_health(cache_key: str, value: Dict[str, Any]) -> None:
    with _HEALTH_CACHE_LOCK:
        _HEALTH_CACHE[cache_key] = (time.monotonic(), dict(value))


def clear_health_cache() -> None:
    with _HEALTH_CACHE_LOCK:
        _HEALTH_CACHE.clear()

SUPPORTED_GEMINI_MODELS = [
    "gemini-3.6-flash",
    "gemini-3.7-flash",
    "gemini-flash-latest",
    "gemini-2.5-pro",
    "gemini-1.5-flash",
    "gemini-2.0-flash",
    "gemini-1.5-pro",
]

SUPPORTED_OLLAMA_MODELS = [
    "llama3.2",
    "llama3",
    "mistral",
    "qwen2",
    "gemma2",
    "phi3",
]


class BaseLLMProvider(ABC):
    """Abstract Base Class defining the contract for LLM generation providers."""

    @property
    @abstractmethod
    def provider_name(self) -> str:
        pass

    @abstractmethod
    def generate(
        self,
        prompt: str,
        temperature: float = 0.2,
        top_p: float = 0.9,
        model_name: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> Tuple[str, float, str]:
        """
        Executes generation against the LLM provider.
        Returns:
            Tuple of (answer_text, latency_seconds, actual_model_used)
        """
        pass

    @abstractmethod
    def check_health(self, base_url: Optional[str] = None, model_name: Optional[str] = None) -> Dict[str, Any]:
        """
        Checks provider connectivity and availability.
        Returns:
            Dict containing connected, status_text, model, available_models, error.
        """
        pass


class OllamaProvider(BaseLLMProvider):
    """Local Ollama LLM provider implementation."""

    @property
    def provider_name(self) -> str:
        return "ollama"

    @classmethod
    def resolve_installed_model(cls, url: str, preferred_model: str) -> Tuple[Optional[str], List[str]]:
        """
        Queries Ollama /api/tags to find matching installed models.
        Returns (resolved_model_name_or_None, list_of_all_installed_models).
        """
        try:
            resp = _http_get(f"{url.rstrip('/')}/api/tags", timeout=2)
            if resp.status_code == 200:
                data = resp.json()
                installed = [m.get("name", "") for m in data.get("models", [])]
                if not installed:
                    return None, []

                # 1. Exact match
                if preferred_model in installed:
                    return preferred_model, installed

                # 2. Tag stem match (e.g. 'llama3.2' -> 'llama3.2:latest')
                pref_stem = preferred_model.split(":")[0].lower()
                for m in installed:
                    if m.split(":")[0].lower() == pref_stem:
                        return m, installed

                # 3. Substring / family match (e.g. 'llama3' -> 'llama3.2:latest')
                for m in installed:
                    if pref_stem in m.lower() or m.lower().startswith(pref_stem):
                        return m, installed

                # 4. Fallback to first available model installed in Ollama
                return installed[0], installed
        except Exception as e:
            logger.debug(f"Ollama tags lookup failed at {url}: {e}")
            return None, []
        return None, []

    def _sync_pool(self, base_url: Optional[str] = None) -> None:
        raw_pool = settings.OLLAMA_BASE_URLS if not base_url else ""
        fallback = base_url or settings.OLLAMA_BASE_URL
        entries = parse_weighted_entries(raw_pool, fallback, provider="ollama", prefix="ollama-node")
        ollama_balancer.sync_nodes(
            entries,
            strategy=settings.LLM_LB_STRATEGY,
            failure_threshold=settings.LLM_CIRCUIT_FAILURE_THRESHOLD,
            cooldown_seconds=settings.LLM_CIRCUIT_COOLDOWN_SECONDS,
        )

    def generate(
        self,
        prompt: str,
        temperature: float = 0.2,
        top_p: float = 0.9,
        model_name: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> Tuple[str, float, str]:
        self._sync_pool(base_url=base_url)
        preferred_model = model_name or settings.OLLAMA_MODEL
        start_time = time.time()

        attempts = max(1, ollama_balancer.node_count())
        tried_ids = set()
        last_url = base_url or settings.OLLAMA_BASE_URL

        for _ in range(attempts):
            node = ollama_balancer.select_node(exclude_ids=tried_ids)
            if node is None:
                break
            tried_ids.add(node.node_id)
            url = node.target
            last_url = url
            node_start = time.perf_counter()

            resolved_model, installed_models = self.resolve_installed_model(url, preferred_model)
            target_model = resolved_model or preferred_model

            try:
                response = _http_post(
                    f"{url.rstrip('/')}/api/generate",
                    json={
                        "model": target_model,
                        "prompt": prompt,
                        "stream": False,
                        "options": {
                            "temperature": temperature,
                            "top_p": top_p,
                        }
                    },
                    timeout=settings.OLLAMA_TIMEOUT_SECONDS
                )

                latency = round(time.time() - start_time, 2)
                node_ms = (time.perf_counter() - node_start) * 1000.0

                if response.status_code == 200:
                    result = response.json()
                    answer = result.get("response", "").strip()
                    ollama_balancer.record_result(node, success=True, latency_ms=node_ms)
                    return answer, latency, target_model
                else:
                    logger.warning(
                        f"Ollama request on {node.node_id} for model '{target_model}' returned status {response.status_code}: {response.text}"
                    )
                    if installed_models and installed_models[0] != target_model:
                        fallback_model = installed_models[0]
                        logger.info(f"Retrying Ollama generation with fallback model '{fallback_model}'...")
                        retry_resp = _http_post(
                            f"{url.rstrip('/')}/api/generate",
                            json={
                                "model": fallback_model,
                                "prompt": prompt,
                                "stream": False,
                                "options": {
                                    "temperature": temperature,
                                    "top_p": top_p
                                }
                            },
                            timeout=settings.OLLAMA_TIMEOUT_SECONDS
                        )
                        latency = round(time.time() - start_time, 2)
                        if retry_resp.status_code == 200:
                            ans = retry_resp.json().get("response", "").strip()
                            ollama_balancer.record_result(
                                node,
                                success=True,
                                latency_ms=(time.perf_counter() - node_start) * 1000.0,
                            )
                            return ans, latency, fallback_model

                    ollama_balancer.record_result(
                        node,
                        success=False,
                        latency_ms=node_ms,
                        error=f"HTTP {response.status_code}",
                    )
                    if len(tried_ids) < attempts:
                        continue
                    return (
                        "Ollama service error: The requested model could not complete generation. "
                        "Make sure the model is downloaded with `ollama pull " + target_model + "`, or switch to Google Gemini.",
                        latency,
                        f"{target_model} (Error)"
                    )

            except Exception as e:
                node_ms = (time.perf_counter() - node_start) * 1000.0
                ollama_balancer.record_result(node, success=False, latency_ms=node_ms, error=type(e).__name__)
                logger.info(f"Ollama connection attempt failed on {node.node_id}: {e}")
                continue

        latency = round(time.time() - start_time, 2)
        return (
            "Ollama is currently offline or unreachable at " + last_url + ".\n\n"
            "• To use local LLM: start Ollama with `ollama serve` and pull a model with `ollama run llama3.2`.\n"
            "• Or switch provider to **Google Gemini** in the top selector to use cloud inference.",
            latency,
            "Ollama Offline"
        )

    def check_health(self, base_url: Optional[str] = None, model_name: Optional[str] = None) -> Dict[str, Any]:
        url = base_url or settings.OLLAMA_BASE_URL
        target_model = model_name or settings.OLLAMA_MODEL
        cache_key = f"ollama:{url.rstrip('/')}:{target_model}"
        cached = _get_cached_health(cache_key)
        if cached is not None:
            return cached

        # Single-flight lock: only 1 outbound probe fires on cold/expired cache
        with _get_health_key_lock(cache_key):
            cached = _get_cached_health(cache_key)
            if cached is not None:
                return cached

            try:
                resp = _http_get(f"{url.rstrip('/')}/api/tags", timeout=1.5)
                if resp.status_code == 200:
                    data = resp.json()
                    models = [m.get("name") for m in data.get("models", []) if m.get("name")]
                    result = {
                        "connected": True,
                        "status_text": "Connected",
                        "model": target_model,
                        "available_models": models if models else SUPPORTED_OLLAMA_MODELS,
                        "error": None,
                    }
                else:
                    result = {
                        "connected": False,
                        "status_text": "Offline",
                        "model": target_model,
                        "available_models": SUPPORTED_OLLAMA_MODELS,
                        "error": f"Ollama returned HTTP {resp.status_code}",
                    }
            except Exception:
                result = {
                    "connected": False,
                    "status_text": "Offline",
                    "model": target_model,
                    "available_models": SUPPORTED_OLLAMA_MODELS,
                    "error": "Ollama is not running. Start with 'ollama serve'.",
                }
            _set_cached_health(cache_key, result)
            return result


class GeminiProvider(BaseLLMProvider):
    """Google Gemini Cloud LLM provider implementation."""

    API_BASE_URL = "https://generativelanguage.googleapis.com/v1beta/models"

    @property
    def provider_name(self) -> str:
        return "gemini"

    def _sync_key_pool(self) -> List[Tuple[str, str, str, int]]:
        entries = parse_weighted_entries(
            settings.GEMINI_API_KEYS,
            settings.GEMINI_API_KEY,
            provider="gemini",
            prefix="gemini-key",
        )
        gemini_balancer.sync_nodes(
            entries,
            strategy=settings.LLM_LB_STRATEGY,
            failure_threshold=settings.LLM_CIRCUIT_FAILURE_THRESHOLD,
            cooldown_seconds=settings.LLM_CIRCUIT_COOLDOWN_SECONDS,
        )
        return entries

    def _get_api_key(self) -> str:
        entries = self._sync_key_pool()
        return entries[0][2] if entries else ""

    def generate(
        self,
        prompt: str,
        temperature: float = 0.2,
        top_p: float = 0.9,
        model_name: Optional[str] = None,
        base_url: Optional[str] = None,
    ) -> Tuple[str, float, str]:
        entries = self._sync_key_pool()
        target_model = model_name or settings.GEMINI_MODEL or "gemini-3.6-flash"
        start_time = time.time()

        if not entries:
            latency = round(time.time() - start_time, 2)
            return (
                "Google Gemini API key is not configured.\n\n"
                "To enable Gemini cloud generation, please set `GEMINI_API_KEY` in your backend `.env` file "
                "or deployment environment variables (get a free key at [Google AI Studio](https://aistudio.google.com/)).",
                latency,
                "Gemini (Unconfigured)"
            )

        models_to_try = [target_model]
        for fallback in SUPPORTED_GEMINI_MODELS:
            if fallback not in models_to_try:
                models_to_try.append(fallback)

        payload = {
            "contents": [
                {
                    "parts": [
                        {"text": prompt}
                    ]
                }
            ],
            "generationConfig": {
                "temperature": temperature,
                "topP": top_p,
                "maxOutputTokens": 3072,
            }
        }

        last_error = ""
        last_status = "Error"
        max_key_attempts = max(1, len(entries))
        tried_nodes = set()

        # Rotate across healthy Gemini API keys using configured algorithm (Round-Robin / WRR / LC / Adaptive)
        for _ in range(max_key_attempts):
            node = gemini_balancer.select_node(exclude_ids=tried_nodes)
            if node is None:
                break
            tried_nodes.add(node.node_id)
            api_key = node.target
            headers = {
                "Content-Type": "application/json",
                "x-goog-api-key": api_key,
            }

            node_start = time.perf_counter()
            key_failed_rate_limit = False
            key_failed_auth = False

            for model in models_to_try:
                endpoint = f"{self.API_BASE_URL}/{model}:generateContent?key={api_key}"
                try:
                    response = _http_post(
                        endpoint,
                        headers=headers,
                        json=payload,
                        timeout=max(25, settings.GEMINI_TIMEOUT_SECONDS)
                    )

                    latency = round(time.time() - start_time, 2)
                    node_ms = (time.perf_counter() - node_start) * 1000.0

                    if response.status_code == 200:
                        gemini_balancer.record_result(node, success=True, latency_ms=node_ms)
                        data = response.json()
                        candidates = data.get("candidates", [])
                        if candidates:
                            parts = candidates[0].get("content", {}).get("parts", [])
                            if parts and "text" in parts[0]:
                                answer = parts[0]["text"].strip()
                                return answer, latency, model

                        return (
                            "No generation candidate returned by Google Gemini.",
                            latency,
                            model
                        )

                    elif response.status_code in [400, 401, 403]:
                        logger.error(f"Gemini API auth/request error on {node.node_id} with model {model}: status {response.status_code}")
                        gemini_balancer.record_result(
                            node,
                            success=False,
                            latency_ms=node_ms,
                            error=f"HTTP {response.status_code}",
                            trip_immediately=True,
                        )
                        last_error = (
                            "Google Gemini API authentication failed. "
                            "Please verify that your `GEMINI_API_KEY` is valid in the server configuration."
                        )
                        last_status = "Auth Error"
                        key_failed_auth = True
                        break

                    elif response.status_code == 429:
                        logger.warning(f"Gemini API rate limit on {node.node_id}, model {model}.")
                        last_error = "Google Gemini rate limit or quota exceeded. Please wait a moment before sending another query."
                        last_status = "Rate Limited"
                        key_failed_rate_limit = True
                        # If multiple keys exist, fail over immediately to the next key slot
                        if len(entries) > 1:
                            gemini_balancer.record_result(node, success=False, latency_ms=node_ms, error="HTTP 429")
                            break
                        continue

                    elif response.status_code in [404, 503]:
                        logger.warning(f"Gemini model {model} on {node.node_id} returned HTTP {response.status_code}. Trying fallback...")
                        last_error = f"Gemini model {model} temporarily unavailable (HTTP {response.status_code})."
                        last_status = "Unavailable"
                        continue

                    else:
                        logger.error(f"Gemini API error HTTP {response.status_code} on {node.node_id}, model {model}: {response.text[:200]}")
                        last_error = f"Google Gemini returned HTTP {response.status_code}."
                        last_status = "Error"
                        continue

                except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
                    logger.warning(f"Gemini model {model} on {node.node_id} connection/timeout ({e}). Trying fallback...")
                    last_error = "Request to Google Gemini timed out or had connection issues."
                    last_status = "Timeout"
                    continue
                except Exception:
                    logger.exception(f"Unexpected error communicating with Gemini API on {node.node_id}, {model}")
                    last_error = "An unexpected error occurred while contacting Google Gemini."
                    last_status = "Error"
                    break

            if not key_failed_auth and not (key_failed_rate_limit and len(entries) > 1):
                node_ms = (time.perf_counter() - node_start) * 1000.0
                gemini_balancer.record_result(node, success=False, latency_ms=node_ms, error=last_status)
                # For single-key auth/exhaustion errors, return immediately
                if len(entries) == 1:
                    break

        latency = round(time.time() - start_time, 2)
        return (
            last_error or "Unable to complete Google Gemini generation. Please try again in a few moments.",
            latency,
            f"{target_model} ({last_status})"
        )

    def check_health(self, base_url: Optional[str] = None, model_name: Optional[str] = None) -> Dict[str, Any]:
        api_key = self._get_api_key()
        target_model = model_name or settings.GEMINI_MODEL or "gemini-1.5-flash"

        if not api_key:
            return {
                "connected": False,
                "status_text": "Missing Key",
                "model": target_model,
                "available_models": SUPPORTED_GEMINI_MODELS,
                "error": "GEMINI_API_KEY environment variable is not configured.",
            }

        cache_key = f"gemini:{target_model}"
        cached = _get_cached_health(cache_key)
        if cached is not None:
            return cached

        # Single-flight lock: only 1 outbound Gemini probe fires on cold/expired cache
        with _get_health_key_lock(cache_key):
            cached = _get_cached_health(cache_key)
            if cached is not None:
                return cached

            try:
                # Lightweight models query to verify API key
                resp = _http_get(
                    "https://generativelanguage.googleapis.com/v1beta/models",
                    headers={"x-goog-api-key": api_key},
                    timeout=3
                )
                if resp.status_code == 200:
                    data = resp.json()
                    raw_models = [
                        m.get("name", "").replace("models/", "")
                        for m in data.get("models", [])
                        if "generateContent" in m.get("supportedGenerationMethods", [])
                    ]
                    available = raw_models if raw_models else SUPPORTED_GEMINI_MODELS
                    result = {
                        "connected": True,
                        "status_text": "Ready",
                        "model": target_model,
                        "available_models": available,
                        "error": None,
                    }
                elif resp.status_code in [400, 401, 403]:
                    result = {
                        "connected": False,
                        "status_text": "Invalid Key",
                        "model": target_model,
                        "available_models": SUPPORTED_GEMINI_MODELS,
                        "error": "GEMINI_API_KEY is invalid or lacks permissions.",
                    }
                elif resp.status_code == 429:
                    result = {
                        "connected": True,
                        "status_text": "Rate Limited",
                        "model": target_model,
                        "available_models": SUPPORTED_GEMINI_MODELS,
                        "error": "Gemini quota exceeded.",
                    }
                else:
                    result = {
                        "connected": False,
                        "status_text": f"HTTP {resp.status_code}",
                        "model": target_model,
                        "available_models": SUPPORTED_GEMINI_MODELS,
                        "error": f"Gemini API returned status {resp.status_code}",
                    }
            except Exception:
                result = {
                    "connected": False,
                    "status_text": "Offline",
                    "model": target_model,
                    "available_models": SUPPORTED_GEMINI_MODELS,
                    "error": "Unable to connect to Google Gemini API.",
                }
            _set_cached_health(cache_key, result)
            return result


_OLLAMA_INSTANCE = OllamaProvider()
_GEMINI_INSTANCE = GeminiProvider()

def get_llm_provider(name: Optional[str] = None) -> BaseLLMProvider:
    """
    Factory resolving provider instance by name ('ollama' or 'gemini').
    Defaults to settings.LLM_PROVIDER.
    """
    selected = (name or settings.LLM_PROVIDER or "ollama").strip().lower()
    if selected == "gemini":
        return _GEMINI_INSTANCE
    return _OLLAMA_INSTANCE
