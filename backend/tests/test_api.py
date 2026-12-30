# pyrefly: ignore [missing-import]
import pytest
# pyrefly: ignore [missing-import]
from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)

def test_health_check():
    response = client.get("/health")
    assert response.status_code == 200
    assert response.json()["status"] == "healthy"

def test_auth_and_protected_flow():
    # 1. Register test user
    email = f"tester_{hash('test')}@example.com"
    reg_resp = client.post("/api/auth/register", json={
        "name": "Integration Tester",
        "email": email,
        "password": "Password123!"
    })
    assert reg_resp.status_code in [200, 201, 400]

    # 2. Login
    login_resp = client.post("/api/auth/login", json={
        "email": email,
        "password": "Password123!"
    })
    assert login_resp.status_code == 200
    token = login_resp.json()["access_token"]
    assert token is not None

    headers = {"Authorization": f"Bearer {token}"}

    # 3. Protected /auth/me
    me_resp = client.get("/api/auth/me", headers=headers)
    assert me_resp.status_code == 200
    assert me_resp.json()["email"] == email

    # 4. Protected /dashboard/stats
    stats_resp = client.get("/api/dashboard/stats", headers=headers)
    assert stats_resp.status_code == 200
    assert "total_documents" in stats_resp.json()

    # 5. Protected /ai/settings
    settings_resp = client.get("/api/ai/settings", headers=headers)
    assert settings_resp.status_code == 200
    assert "top_k" in settings_resp.json()
