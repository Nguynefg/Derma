"""Hồ sơ, đổi mật khẩu, bài đã lưu và lịch sử tra cứu."""

from tests.conftest import PASSWORD, first_disease_id

NEW_PASSWORD = "Moi#Pass2026"


def test_edit_profile(client, user):
    _, csrf = user
    response = client.patch("/api/v1/auth/profile", json={"name": "  Tên mới  "},
                            headers={"X-CSRF-Token": csrf})
    assert response.status_code == 200
    assert response.json()["user"]["name"] == "Tên mới"
    assert client.patch("/api/v1/auth/profile", json={"name": "   "},
                        headers={"X-CSRF-Token": csrf}).status_code == 422
    assert client.patch("/api/v1/auth/profile", json={"name": "A", "role": "admin"},
                        headers={"X-CSRF-Token": csrf}).status_code == 422


def test_change_password_flow(client, user):
    email, csrf = user
    wrong = client.post("/api/v1/auth/password", headers={"X-CSRF-Token": csrf},
                        json={"current_password": "Sai#12345", "new_password": NEW_PASSWORD})
    assert wrong.status_code == 400
    weak = client.post("/api/v1/auth/password", headers={"X-CSRF-Token": csrf},
                       json={"current_password": PASSWORD, "new_password": "abc"})
    assert weak.status_code == 422
    same = client.post("/api/v1/auth/password", headers={"X-CSRF-Token": csrf},
                       json={"current_password": PASSWORD, "new_password": PASSWORD})
    assert same.status_code == 422
    ok = client.post("/api/v1/auth/password", headers={"X-CSRF-Token": csrf},
                     json={"current_password": PASSWORD, "new_password": NEW_PASSWORD})
    assert ok.status_code == 200
    new_csrf = ok.json()["csrf"]
    assert new_csrf != csrf
    assert client.get("/api/v1/auth/me").status_code == 200  # cookie rotated, still signed in
    client.cookies.clear()
    old = client.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
    assert old.status_code == 401
    new = client.post("/api/v1/auth/login", json={"email": email, "password": NEW_PASSWORD})
    assert new.status_code == 200


def test_password_change_revokes_other_sessions(client, user):
    from fastapi.testclient import TestClient

    from app.main import app

    email, csrf = user
    with TestClient(app) as other:
        other.post("/api/v1/auth/login", json={"email": email, "password": PASSWORD})
        assert other.get("/api/v1/auth/me").status_code == 200
        client.post("/api/v1/auth/password", headers={"X-CSRF-Token": csrf},
                    json={"current_password": PASSWORD, "new_password": NEW_PASSWORD})
        assert other.get("/api/v1/auth/me").status_code == 401


def test_bookmarks_add_list_remove(client, user):
    _, csrf = user
    disease_id = first_disease_id(client)
    headers = {"X-CSRF-Token": csrf}
    assert client.get("/api/v1/bookmarks").json() == []
    assert client.put(f"/api/v1/bookmarks/{disease_id}", headers=headers).status_code == 204
    assert client.put(f"/api/v1/bookmarks/{disease_id}", headers=headers).status_code == 204
    assert len(client.get("/api/v1/bookmarks").json()) == 1  # idempotent
    assert client.delete(f"/api/v1/bookmarks/{disease_id}", headers=headers).status_code == 204
    assert client.get("/api/v1/bookmarks").json() == []
    assert client.put("/api/v1/bookmarks/999999", headers=headers).status_code == 404


def test_history_requires_consent(client, user):
    _, csrf = user
    body = {"consent": False, "mode": "keyword", "query": "chàm", "result_ids": []}
    assert client.post("/api/v1/history", json=body,
                       headers={"X-CSRF-Token": csrf}).status_code == 422


def test_history_save_list_delete(client, user):
    _, csrf = user
    headers = {"X-CSRF-Token": csrf}
    disease_id = first_disease_id(client)
    body = {"consent": True, "mode": "keyword", "query": "chàm", "result_ids": [disease_id]}
    first = client.post("/api/v1/history", json=body, headers=headers)
    assert first.status_code == 201
    client.post("/api/v1/history", json={**body, "query": "mụn"}, headers=headers)
    rows = client.get("/api/v1/history").json()
    assert [r["query"] for r in rows][:2] == ["mụn", "chàm"] or len(rows) == 2
    assert rows[0]["results"]
    assert client.delete(f"/api/v1/history/{first.json()['id']}", headers=headers).status_code == 204
    assert len(client.get("/api/v1/history").json()) == 1
    assert client.delete("/api/v1/history", headers=headers).status_code == 204
    assert client.get("/api/v1/history").json() == []


def test_history_rejects_unknown_results(client, user):
    _, csrf = user
    body = {"consent": True, "mode": "keyword", "query": "x", "result_ids": ["999999"]}
    assert client.post("/api/v1/history", json=body,
                       headers={"X-CSRF-Token": csrf}).status_code == 422


def test_cannot_delete_other_users_history(client, user):
    _, csrf = user
    disease_id = first_disease_id(client)
    body = {"consent": True, "mode": "keyword", "query": "riêng", "result_ids": [disease_id]}
    history_id = client.post("/api/v1/history", json=body,
                             headers={"X-CSRF-Token": csrf}).json()["id"]
    client.cookies.clear()
    other = client.post("/api/v1/auth/register",
                        json={"email": "khac-history@example.com", "password": PASSWORD}).json()
    response = client.delete(f"/api/v1/history/{history_id}",
                             headers={"X-CSRF-Token": other["csrf"]})
    assert response.status_code == 404


def test_google_account_is_marked(client, user):
    """Giao diện dựa vào cờ này để ẩn form đổi mật khẩu của tài khoản tạo bằng Google."""
    from sqlalchemy import select

    from app.database.connection import SessionLocal
    from app.database.models import GoogleIdentity, User

    assert client.get("/api/v1/auth/me").json()["user"]["google"] is False
    with SessionLocal() as db:
        owner = db.scalar(select(User.id).where(User.email == user[0]))
        db.add(GoogleIdentity(subject="google-" + user[0], user_id=owner))
        db.commit()
    assert client.get("/api/v1/auth/me").json()["user"]["google"] is True
