"""Shared fixtures: an isolated SQLite database and image folder for every test run."""

import os
import sys
import tempfile
import uuid
from pathlib import Path

import pytest

# Configure the environment before the application is imported.
_TMP = Path(tempfile.mkdtemp(prefix="derma-test-"))
os.environ.pop("DATABASE_URL", None)
os.environ["DERMA_DATABASE_CONFIG"] = str(_TMP / "no-sqlserver.json")
os.environ["DATA_DIR"] = str(_TMP / "data")
os.environ["DERMA_IMAGE_STORAGE"] = str(_TMP / "images")
os.environ["DERMA_IMAGE_MODEL_CARD"] = "off"
os.environ["GEMINI_API_KEY"] = ""
os.environ["GOOGLE_CLIENT_ID"] = ""
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from fastapi.testclient import TestClient  # noqa: E402

from app.core import security  # noqa: E402
from app.main import app  # noqa: E402

PASSWORD = "Derma#2026"


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as test_client:
        yield test_client


@pytest.fixture(autouse=True)
def reset_rate_limits():
    security._buckets.clear()
    yield
    security._buckets.clear()


@pytest.fixture
def user(client):
    """Register a fresh account; returns (email, csrf). Cookies stay on the client."""
    client.cookies.clear()
    email = f"user-{uuid.uuid4().hex[:10]}@example.com"
    response = client.post(
        "/api/v1/auth/register", json={"email": email, "password": PASSWORD, "name": "Kiểm thử"}
    )
    assert response.status_code == 201, response.text
    yield email, response.json()["csrf"]
    client.cookies.clear()


@pytest.fixture
def admin(client, user):
    """Promote the fresh account to administrator directly in the database."""
    from sqlalchemy import select

    from app.database.connection import SessionLocal
    from app.database.models import User

    email, csrf = user
    with SessionLocal() as db:
        db.scalar(select(User).where(User.email == email)).role = "admin"
        db.commit()
    return email, csrf


def first_disease_id(client):
    return client.get("/api/v1/diseases").json()["items"][0]["id"]
