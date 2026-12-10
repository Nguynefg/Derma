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
