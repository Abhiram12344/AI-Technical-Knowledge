import pytest
from unittest.mock import patch, MagicMock
from app.rag.llm_providers import (
    OllamaProvider,
    GeminiProvider,
    get_llm_provider,
    SUPPORTED_GEMINI_MODELS,
    SUPPORTED_OLLAMA_MODELS,
)
from app.rag.generator import AnswerGenerator
from app.core.config import settings

def test_get_llm_provider():
    p_ollama = get_llm_provider("ollama")
    assert isinstance(p_ollama, OllamaProvider)
    assert p_ollama.provider_name == "ollama"

    p_gemini = get_llm_provider("gemini")
    assert isinstance(p_gemini, GeminiProvider)
    assert p_gemini.provider_name == "gemini"


def test_gemini_missing_api_key(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "")
    provider = GeminiProvider()
    
    ans, latency, model = provider.generate(
        prompt="Test prompt",
        temperature=0.2,
        top_p=0.9,
        model_name="gemini-1.5-flash"
    )
    assert "Google Gemini API key is not configured" in ans
    assert "Unconfigured" in model

    health = provider.check_health()
    assert health["connected"] is False
    assert health["status_text"] == "Missing Key"


def test_gemini_mocked_success(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-api-key-123")
    provider = GeminiProvider()

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "candidates": [
            {
                "content": {
                    "parts": [{"text": "### 1. 💡 Simple Overview\nThis is a mocked Gemini response."}]
                }
            }
        ]
    }

    with patch("requests.post", return_value=mock_resp) as mock_post:
        ans, latency, model = provider.generate(
            prompt="Explain deadlock",
            temperature=0.2,
            top_p=0.9,
            model_name="gemini-1.5-flash"
        )
        assert "This is a mocked Gemini response" in ans
        assert model == "gemini-1.5-flash"
        assert latency >= 0.0
        
        # Verify headers were passed securely
        call_kwargs = mock_post.call_args[1]
        assert call_kwargs["headers"]["x-goog-api-key"] == "test-api-key-123"


def test_gemini_rate_limit_error(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-api-key-123")
    provider = GeminiProvider()

    mock_resp = MagicMock()
    mock_resp.status_code = 429
    mock_resp.text = "RESOURCE_EXHAUSTED"

    with patch("requests.post", return_value=mock_resp):
        ans, latency, model = provider.generate(
            prompt="Explain deadlock",
            model_name="gemini-1.5-flash"
        )
        assert "rate limit or quota exceeded" in ans.lower()
        assert "Rate Limited" in model


def test_gemini_auth_error(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "invalid-key")
    provider = GeminiProvider()

    mock_resp = MagicMock()
    mock_resp.status_code = 403
    mock_resp.text = "API_KEY_INVALID"

    with patch("requests.post", return_value=mock_resp):
        ans, latency, model = provider.generate(
            prompt="Explain deadlock",
            model_name="gemini-1.5-flash"
        )
        assert "authentication failed" in ans.lower()
        # Ensure raw key is not in the message
        assert "invalid-key" not in ans


def test_answer_generator_delegation(monkeypatch):
    monkeypatch.setattr(settings, "GEMINI_API_KEY", "test-api-key-123")
    
    sample_chunks = [
        {
            "document_name": "OS_Notes.pdf",
            "page_number": 1,
            "content": "Deadlock requires mutual exclusion, hold and wait, no preemption, and circular wait."
        }
    ]

    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "candidates": [
            {
                "content": {
                    "parts": [{"text": "Deadlock breakdown response"}]
                }
            }
        ]
    }

    with patch("requests.post", return_value=mock_resp):
        ans, latency, model = AnswerGenerator.generate_answer(
            question="What is deadlock?",
            chunks=sample_chunks,
            style="Technical",
            provider="gemini",
            model_name="gemini-1.5-flash"
        )
        assert ans == "Deadlock breakdown response"
        assert model == "gemini-1.5-flash"
