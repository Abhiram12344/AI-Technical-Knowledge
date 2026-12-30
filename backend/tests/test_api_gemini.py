import pytest
from unittest.mock import patch, MagicMock
from app.main import app

def test_ai_status_dual_providers(client):
    # Register/login user
    email = "provider_tester@example.com"
    client.post("/api/auth/register", json={
        "name": "Provider Tester",
        "email": email,
        "password": "Password123!"
    })
    login_resp = client.post("/api/auth/login", json={
        "email": email,
        "password": "Password123!"
    })
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Test /api/ai/status
    status_resp = client.get("/api/ai/status", headers=headers)
    assert status_resp.status_code == 200
    data = status_resp.json()
    assert "active_provider" in data
    assert "providers" in data
    assert "ollama" in data["providers"]
    assert "gemini" in data["providers"]
    assert "gemini_model" in data


def test_update_settings_provider(client):
    email = "settings_tester@example.com"
    client.post("/api/auth/register", json={
        "name": "Settings Tester",
        "email": email,
        "password": "Password123!"
    })
    login_resp = client.post("/api/auth/login", json={
        "email": email,
        "password": "Password123!"
    })
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Switch provider to gemini
    update_resp = client.put("/api/ai/settings", headers=headers, json={
        "llm_provider": "gemini",
        "gemini_model": "gemini-2.0-flash",
        "top_k": 4
    })
    assert update_resp.status_code == 200
    updated = update_resp.json()
    assert updated["llm_provider"] == "gemini"
    assert updated["gemini_model"] == "gemini-2.0-flash"
    assert updated["top_k"] == 4


def test_chat_ask_with_gemini_provider(client):
    email = "chat_gemini_tester@example.com"
    client.post("/api/auth/register", json={
        "name": "Chat Gemini Tester",
        "email": email,
        "password": "Password123!"
    })
    login_resp = client.post("/api/auth/login", json={
        "email": email,
        "password": "Password123!"
    })
    token = login_resp.json()["access_token"]
    headers = {"Authorization": f"Bearer {token}"}

    # Mock Gemini response
    mock_resp = MagicMock()
    mock_resp.status_code = 200
    mock_resp.json.return_value = {
        "candidates": [
            {
                "content": {
                    "parts": [{"text": "### 1. 🏛️ Architectural Definition\nDeadlock definition from Gemini."}]
                }
            }
        ]
    }

    with patch("requests.post", return_value=mock_resp):
        ask_resp = client.post("/api/chat/ask", headers=headers, json={
            "question": "What is deadlock?",
            "answer_style": "Technical",
            "provider": "gemini"
        })
        assert ask_resp.status_code == 200
        msg = ask_resp.json()
        assert "role" in msg
        assert msg["role"] == "assistant"
        assert msg["answer_style"] == "Technical"
