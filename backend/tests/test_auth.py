from conftest import make_user


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["database"] is True


def test_register_login_refresh_logout(client):
    u = make_user(client)
    assert client.get("/api/users/me", headers=u["headers"]).json()["email"] == u["email"]
    r = client.post("/api/auth/login", json={"email": u["email"], "password": "wrongpass1"})
    assert r.status_code == 401 and r.json()["detail"]["code"] == "invalid_credentials"
    r = client.post("/api/auth/login", json={"email": u["email"].upper(), "password": u["password"]})
    assert r.status_code == 200
    # refresh rotates the token; old one stops working
    r1 = client.post("/api/auth/refresh", json={"refresh_token": u["refresh"]})
    assert r1.status_code == 200
    assert client.post("/api/auth/refresh", json={"refresh_token": u["refresh"]}).status_code == 401
    h = {"Authorization": f"Bearer {r1.json()['access_token']}"}
    assert client.post("/api/auth/logout", headers=h).status_code == 204
    assert client.get("/api/users/me", headers=h).status_code == 401


def test_duplicate_and_weak_password(client):
    u = make_user(client)
    r = client.post("/api/auth/register", json={"email": u["email"], "password": "secret123", "display_name": "X"})
    assert r.status_code == 409
    r = client.post("/api/auth/register", json={"email": "weak@example.com", "password": "onlyletters", "display_name": "X"})
    assert r.status_code == 422


def test_unauthenticated_rejected(client):
    for path in ("/api/voice-profiles", "/api/memories", "/api/reminders", "/api/conversations", "/api/privacy/data"):
        assert client.get(path).status_code == 401
    assert client.get("/api/voice-profiles", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_password_reset_dev_flow(client):
    u = make_user(client)
    r = client.post("/api/auth/password-reset/request", json={"email": u["email"]})
    code = r.json()["dev_reset_code"]
    assert client.post("/api/auth/password-reset/confirm", json={"token": "wrong-code-123", "new_password": "newpass123"}).status_code == 400
    assert client.post("/api/auth/password-reset/confirm", json={"token": code, "new_password": "newpass123"}).status_code == 200
    # old sessions revoked
    assert client.get("/api/users/me", headers=u["headers"]).status_code == 401
    assert client.post("/api/auth/login", json={"email": u["email"], "password": "newpass123"}).status_code == 200
    # unknown email gives the same generic answer (no account enumeration)
    r = client.post("/api/auth/password-reset/request", json={"email": "nobody@example.com"})
    assert r.status_code == 200 and "dev_reset_code" not in r.json()


def test_settings(client, user):
    h = user["headers"]
    s = client.get("/api/users/me/settings", headers=h).json()
    assert s["training_consent"] is False and s["emotional_analysis_enabled"] is True
    r = client.patch("/api/users/me/settings", json={"assistant_voice": "male", "preferred_language": "roman_ur"}, headers=h)
    assert r.json()["assistant_voice"] == "male"
    assert client.patch("/api/users/me/settings", json={"speech_rate": 9}, headers=h).status_code == 422
    sess = client.get("/api/users/me/sessions", headers=h).json()
    assert any(x["current"] for x in sess)
