"""Accounts, sessions, CSRF and role checks."""

from tests.conftest import PASSWORD


def test_weak_password_rejected(client):
    response = client.post(
        "/api/v1/auth/register", json={"email": "weak@example.com", "password": "abc"}
    )
    assert response.status_code == 422


def test_invalid_email_rejected(client):
    response = client.post(
        "/api/v1/auth/register", json={"email": "not-an-email", "password": PASSWORD}
    )
    assert response.status_code == 422


def test_register_me_logout(client, user):
    email, csrf = user
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["user"]["email"] == email
    assert me.json()["user"]["role"] == "user"
    assert "password_hash" not in me.json()["user"]
    assert client.post("/api/v1/auth/logout", headers={"X-CSRF-Token": csrf}).status_code == 204
    client.cookies.clear()
    assert client.get("/api/v1/auth/me").status_code == 401


def test_duplicate_email_rejected(client, user):
    email, _ = user
    response = client.post("/api/v1/auth/register", json={"email": email, "password": PASSWORD})
    assert response.status_code == 409


def test_login_wrong_password(client, user):
    email, _ = user
    client.cookies.clear()
    response = client.post("/api/v1/auth/login", json={"email": email, "password": "Wrong#123"})
    assert response.status_code == 401


def test_login_ok(client, user):
    email, _ = user
    client.cookies.clear()
    response = client.post(
        "/api/v1/auth/login", json={"email": email.upper(), "password": PASSWORD}
    )
    assert response.status_code == 200
    assert response.json()["csrf"]


def test_state_change_requires_csrf(client, user):
    disease = client.get("/api/v1/diseases").json()
    items = disease["items"] if isinstance(disease, dict) else disease
    disease_id = items[0]["id"]
    assert client.put(f"/api/v1/bookmarks/{disease_id}").status_code == 403
    _, csrf = user
    ok = client.put(f"/api/v1/bookmarks/{disease_id}", headers={"X-CSRF-Token": csrf})
    assert ok.status_code == 204
    saved = client.get("/api/v1/bookmarks").json()
    assert any(str(item["id"]) == str(disease_id) for item in saved)


def test_guest_cannot_use_private_endpoints(client):
    client.cookies.clear()
    assert client.get("/api/v1/bookmarks").status_code == 401
    assert client.get("/api/v1/history").status_code == 401


def test_normal_user_is_not_admin(client, user):
    assert client.get("/api/v1/admin/users").status_code == 403
    assert client.get("/api/v1/admin/statistics").status_code == 403


def test_auth_rate_limit(client):
    statuses = [
        client.post(
            "/api/v1/auth/login", json={"email": "nobody@example.com", "password": PASSWORD}
        ).status_code
        for _ in range(16)
    ]
    assert statuses[-1] == 429


def test_google_login_unconfigured_returns_503(client):
    """Không có GOOGLE_CLIENT_ID thì đăng nhập Google báo dịch vụ chưa sẵn sàng."""
    client.cookies.clear()
    assert client.get("/api/v1/auth/providers").json().get("google") in (None, False, {}, "")
    response = client.post("/api/v1/auth/google", json={"credential": "x" * 40})
    assert response.status_code == 503
