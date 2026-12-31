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

    # Ảnh đại diện: cần CSRF, được cắt vuông, chỉ chủ tài khoản xem được, xóa được.
    import io

    from PIL import Image

    def picture(fmt="PNG"):
        stream = io.BytesIO()
        Image.new("RGB", (640, 400), "#0b57d0").save(stream, format=fmt)
        return {"file": ("anh", stream.getvalue(), "image/png")}

    token = {"X-CSRF-Token": csrf}
    assert client.get("/api/v1/auth/me").json()["user"]["avatar"] is None
    assert client.put("/api/v1/auth/avatar", files=picture()).status_code == 403
    assert client.put("/api/v1/auth/avatar", files=picture("GIF"), headers=token).status_code == 415
    url = client.put("/api/v1/auth/avatar", files=picture(), headers=token).json()["user"]["avatar"]
    shown = client.get(url)
    assert shown.headers["cache-control"] == "no-store"
    assert Image.open(io.BytesIO(shown.content)).size == (320, 320)
    cookies = dict(client.cookies)
    client.cookies.clear()
    assert client.get(url).status_code == 401
    client.cookies.update(cookies)
    assert client.delete("/api/v1/auth/avatar", headers=token).json()["user"]["avatar"] is None
    assert client.get(url).status_code == 404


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


def test_google_login_unconfigured_returns_503(client, monkeypatch):
    """Chưa cấu hình thì báo 503; đã cấu hình thì chỉ nhận token Google cấp cho chính web này."""
    from app.modules.auth import google

    client.cookies.clear()
    assert client.get("/api/v1/auth/providers").json().get("google") in (None, False, {}, "")
    body = {"access_token": "x" * 40, "state": "s" * 40}
    assert client.post("/api/v1/auth/google", json=body).status_code == 503

    class Reply:
        def __init__(self, status_code, data):
            self.status_code, self.data = status_code, data

        def json(self):
            return self.data

        def raise_for_status(self):
            assert self.status_code < 400

    audience = "derma-test.apps.googleusercontent.com"
    info = {"aud": "trang-khac.apps.googleusercontent.com", "sub": "g-access-1"}
    profile = {"sub": "g-access-1", "email": "gg-access@example.com", "email_verified": False, "name": "Thu"}
    monkeypatch.setenv("GOOGLE_CLIENT_ID", audience)
    monkeypatch.setattr(google, "rate_limit", lambda *args: None)
    monkeypatch.setattr(google.requests, "post", lambda *a, **k: Reply(200 if info else 400, info))
    monkeypatch.setattr(google.requests, "get", lambda *a, **k: Reply(200, profile))

    def login(state=None):
        nonce = client.get("/api/v1/auth/providers").json()["google"]["nonce"]
        return client.post("/api/v1/auth/google", json={**body, "state": state or nonce})

    assert login().status_code == 401  # token của ứng dụng khác
    info["aud"] = audience
    assert login("sai" * 10).status_code == 403
    assert login().status_code == 401  # email chưa xác minh
    profile["email_verified"] = True
    profile["sub"] = "nguoi-khac"
    assert login().status_code == 401
    profile["sub"] = "g-access-1"
    first = login()
    assert first.status_code == 200 and first.json()["user"]["google"] is True
    client.cookies.clear()
    assert login().json()["user"]["id"] == first.json()["user"]["id"]
    info.clear()
    assert login().status_code == 401  # Google không nhận token
    client.cookies.clear()
