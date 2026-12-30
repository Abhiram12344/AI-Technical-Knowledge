from app.core.config import settings


STRONG_PW = "StrongPass1!"
STRONG_PW_2 = "BetterPass2@"


def test_register_weak_password_rejected(client):
    resp = client.post("/api/auth/register", json={
        "name": "Weak User",
        "email": "weak@example.com",
        "password": "simplepassword",
    })
    assert resp.status_code == 422


def test_full_production_auth_lifecycle(client):
    email = "prod_user@example.com"

    # 1. Register
    reg = client.post("/api/auth/register", json={
        "name": "Prod Engineer",
        "email": email,
        "password": STRONG_PW,
        "remember_me": True,
    })
    assert reg.status_code == 201
    reg_data = reg.json()
    assert reg_data["access_token"]
    assert reg_data["refresh_token"]
    assert reg_data["user"]["email"] == email
    assert reg_data["user"]["role"] == "user"
    assert reg_data["user"]["is_active"] is True

    # 2. Duplicate registration rejected
    dup = client.post("/api/auth/register", json={
        "name": "Dup Engineer",
        "email": email.upper(),
        "password": STRONG_PW,
    })
    assert dup.status_code == 400

    # 3. Refresh token rotation
    old_refresh = reg_data["refresh_token"]
    ref = client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
    assert ref.status_code == 200
    ref_data = ref.json()
    assert ref_data["refresh_token"] != old_refresh
    access_token = ref_data["access_token"]
    new_refresh = ref_data["refresh_token"]
    headers = {"Authorization": f"Bearer {access_token}"}

    # 4. Old refresh token is revoked and cannot be reused
    reuse = client.post("/api/auth/refresh", json={"refresh_token": old_refresh})
    assert reuse.status_code == 401

    # 5. Update profile persisted in DB
    upd = client.put("/api/auth/me", headers=headers, json={"name": "Updated Engineer"})
    assert upd.status_code == 200
    assert upd.json()["name"] == "Updated Engineer"

    me = client.get("/api/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["name"] == "Updated Engineer"

    # 6. Active sessions list & audit logs
    sessions = client.get("/api/auth/sessions", headers=headers)
    assert sessions.status_code == 200
    assert len(sessions.json()) >= 1

    logs = client.get("/api/auth/audit-logs", headers=headers)
    assert logs.status_code == 200
    event_types = [entry["event_type"] for entry in logs.json()]
    assert "register" in event_types
    assert "profile_updated" in event_types

    # 7. Change password revokes active refresh tokens
    chg = client.post("/api/auth/change-password", headers=headers, json={
        "current_password": STRONG_PW,
        "new_password": STRONG_PW_2,
    })
    assert chg.status_code == 200

    revoked = client.post("/api/auth/refresh", json={"refresh_token": new_refresh})
    assert revoked.status_code == 401

    # 8. Login with new password succeeds
    login = client.post("/api/auth/login", json={
        "email": email,
        "password": STRONG_PW_2,
        "remember_me": False,
    })
    assert login.status_code == 200
    sess_refresh = login.json()["refresh_token"]

    # 9. Logout revokes refresh token
    out = client.post("/api/auth/logout", json={"refresh_token": sess_refresh})
    assert out.status_code == 200
    after_out = client.post("/api/auth/refresh", json={"refresh_token": sess_refresh})
    assert after_out.status_code == 401


def test_login_lockout_after_failed_attempts(client):
    email = "lockout_user@example.com"
    reg = client.post("/api/auth/register", json={
        "name": "Lockout Test",
        "email": email,
        "password": STRONG_PW,
    })
    assert reg.status_code == 201

    for _ in range(settings.RATE_LIMIT_LOGIN_MAX_ATTEMPTS - 1):
        r = client.post("/api/auth/login", json={"email": email, "password": "WrongPassword1!"})
        assert r.status_code == 401

    # Final attempt triggers lockout (429)
    locked = client.post("/api/auth/login", json={"email": email, "password": "WrongPassword1!"})
    assert locked.status_code == 429

    # Even right password is blocked during lockout window
    blocked = client.post("/api/auth/login", json={"email": email, "password": STRONG_PW})
    assert blocked.status_code == 429


def test_forgot_and_reset_password_flow(client, monkeypatch):
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    email = "reset_user@example.com"
    client.post("/api/auth/register", json={
        "name": "Reset Tester",
        "email": email,
        "password": STRONG_PW,
    })

    # Unknown email returns same generic message without leaking token
    unknown = client.post("/api/auth/forgot-password", json={"email": "nobody@example.com"})
    assert unknown.status_code == 200
    assert unknown.json()["dev_reset_token"] is None

    # Valid email generates DB token in dev mode (SMTP unconfigured)
    fp = client.post("/api/auth/forgot-password", json={"email": email})
    assert fp.status_code == 200
    reset_token = fp.json()["dev_reset_token"]
    assert reset_token is not None

    # In production mode, token is never leaked
    monkeypatch.setattr(settings, "ENVIRONMENT", "production")
    fp_prod = client.post("/api/auth/forgot-password", json={"email": email})
    assert fp_prod.status_code == 200
    assert fp_prod.json()["dev_reset_token"] is None

    # Request a fresh dev token to complete the reset
    monkeypatch.setattr(settings, "ENVIRONMENT", "development")
    fp2 = client.post("/api/auth/forgot-password", json={"email": email})
    token2 = fp2.json()["dev_reset_token"]

    # Previous token invalidated when new one issued
    old_used = client.post("/api/auth/reset-password", json={
        "token": reset_token,
        "new_password": STRONG_PW_2,
    })
    assert old_used.status_code == 400

    # New token works once
    ok = client.post("/api/auth/reset-password", json={
        "token": token2,
        "new_password": STRONG_PW_2,
    })
    assert ok.status_code == 200

    # Cannot reuse token
    reuse = client.post("/api/auth/reset-password", json={
        "token": token2,
        "new_password": STRONG_PW,
    })
    assert reuse.status_code == 400

    # Login with new password succeeds
    login = client.post("/api/auth/login", json={"email": email, "password": STRONG_PW_2})
    assert login.status_code == 200


def test_health_endpoint_reports_database(client):
    resp = client.get("/health")
    assert resp.status_code == 200
    data = resp.json()
    assert data["status"] == "healthy"
    assert data["database"]["connected"] is True
    assert "dialect" in data["database"]


def test_neon_database_url_normalization():
    from app.core.config import Settings

    raw = 'DATABASE_URL="postgres://user:pass@ep-demo.aws.neon.tech/neondb?sslmode=require&channel_binding=require"'
    normalized = Settings.normalize_database_url(raw)
    assert normalized == "postgresql://user:pass@ep-demo.aws.neon.tech/neondb?sslmode=require"

