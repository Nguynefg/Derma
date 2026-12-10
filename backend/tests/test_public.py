"""Guest features: health, library, symptoms, assistant without external AI."""


def test_health(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json()["status"] == "ok"


def test_library_lists_published_diseases(client):
    response = client.get("/api/v1/diseases")
    assert response.status_code == 200
    assert response.content  # seeded library is not empty


def test_disease_detail_and_missing(client):
    body = client.get("/api/v1/diseases").json()
    items = body["items"] if isinstance(body, dict) else body
    first = items[0]
    detail = client.get(f"/api/v1/diseases/{first['id']}")
    assert detail.status_code == 200
    assert detail.json()["name"] == first["name"]
    assert client.get("/api/v1/diseases/999999999").status_code == 404


def test_symptom_search(client):
    symptoms = client.get("/api/v1/symptoms").json()
    assert symptoms, "seed should create symptoms"
    response = client.post(
        "/api/v1/search/symptoms", json={"symptoms": [{"id": symptoms[0]["id"]}]}
    )
    assert response.status_code == 200


def test_symptom_search_requires_a_symptom(client):
    response = client.post("/api/v1/search/symptoms", json={"symptoms": []})
    assert response.status_code == 422


def test_chat_is_local_without_opt_in(client):
    response = client.post("/api/v1/chat", json={"question": "Bệnh chàm có triệu chứng gì?"})
    assert response.status_code == 200
    data = response.json()
    # Trả lời từ thư viện (BM25 hoặc mục bài theo ý định), không gọi dịch vụ ngoài.
    assert data["method"] in {"bm25-extractive-v1", "intent-section-v1"}
    assert not data.get("external_sources")
    assert data["status"] in {"supported", "insufficient_evidence", "general"}


def test_model_status_reports_components(client):
    data = client.get("/api/v1/models/status").json()
    assert {"image_model", "questions", "retrieval"} <= set(data)


def test_google_sign_in_disabled_without_client_id(client):
    assert client.get("/api/v1/auth/providers").json() == {"google": None}


def test_frontend_routes_serve_index_or_404(client, tmp_path, monkeypatch):
    """F5 ở /thu-vien, /tro-ly... trả trang giao diện; đường dẫn lạ vẫn 404; API không bị ảnh hưởng."""
    import app.main as main

    (tmp_path / "index.html").write_text("<!doctype html><title>Derma</title>", encoding="utf-8")
    monkeypatch.setattr(main, "FRONTEND", tmp_path)
    for path in ["/", "/thu-vien", "/tro-ly", "/trieu-chung", "/hinh-anh", "/lich-su",
                 "/nguon", "/tai-khoan", "/quan-tri", "/thu-vien?bai=1"]:
        response = client.get(path)
        assert response.status_code == 200, path
        assert "Derma" in response.text
    assert client.get("/khong-ton-tai").status_code == 404
    assert client.get("/api/v1/khong-ton-tai").status_code == 404
    assert client.get("/api/v1/health").json()["status"] == "ok"


def test_frontend_routes_match_backend():
    """Danh sách đường dẫn ở frontend và backend phải giống nhau."""
    import re
    from pathlib import Path

    import app.main as main

    routes = Path(__file__).resolve().parents[2] / "frontend/src/app/routes.ts"
    if not routes.exists():
        import pytest
        pytest.skip("không có mã frontend")
    paths = set(re.findall(r"'/([a-z-]+)'", routes.read_text(encoding="utf-8")))
    assert paths == main.FRONTEND_ROUTES
