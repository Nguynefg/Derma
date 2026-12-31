"""Middleware safeguards and helpers."""

import pytest
from fastapi import HTTPException

from app.core.security import hash_password, verify_password
from app.modules.images.image_store import image_path


def test_foreign_origin_blocked(client):
    response = client.post(
        "/api/v1/auth/login",
        json={"email": "a@example.com", "password": "X"},
        headers={"Origin": "https://evil.example"},
    )
    assert response.status_code == 403
    assert response.headers["X-Frame-Options"] == "DENY"  # phản hồi từ chối cũng có tiêu đề bảo mật


def test_oversized_body_rejected(client):
    response = client.post(
        "/api/v1/chat",
        content=b"x" * (6 * 1024 * 1024 + 1),
        headers={"Content-Type": "application/json"},
    )
    assert response.status_code == 413


def test_security_headers(client):
    headers = client.get("/api/v1/health").headers
    assert headers["X-Content-Type-Options"] == "nosniff"
    assert headers["X-Frame-Options"] == "DENY"
    assert headers["Cache-Control"] == "no-store"
    assert "script-src 'self'" in client.get("/khong-co").headers["Content-Security-Policy"]


def test_validation_errors_do_not_echo_input(client):
    secret = "Sup3r#Secret-value"
    response = client.post("/api/v1/auth/register", json={"email": "bad", "password": secret})
    assert response.status_code == 422
    assert secret not in response.text


def test_password_hashing():
    encoded = hash_password("Derma#2026")
    assert encoded.startswith("scrypt$")
    assert verify_password("Derma#2026", encoded)
    assert not verify_password("derma#2026", encoded)
    assert not verify_password("anything", "broken")


@pytest.mark.parametrize("value", ["../../etc/passwd", "abc", "..\\x"])
def test_image_path_rejects_non_uuid(value):
    with pytest.raises(HTTPException):
        image_path(value)


def test_unhandled_error_hides_details():
    """Lỗi bất ngờ trả 500 chung chung, không lộ thông báo lỗi, đường dẫn hay stack trace."""
    from fastapi.testclient import TestClient

    from app.database.connection import get_db
    from app.main import app

    def broken_db():
        raise RuntimeError(r"secret C:\derma\backend\database.local.json")

    app.dependency_overrides[get_db] = broken_db
    try:
        # Không dùng "with" để không chạy lại phần khởi động (seed) của ứng dụng.
        response = TestClient(app, raise_server_exceptions=False).get("/api/v1/diseases")
    finally:
        app.dependency_overrides.pop(get_db, None)
    assert response.status_code == 500
    assert "secret" not in response.text and "Traceback" not in response.text
    assert "database.local.json" not in response.text
