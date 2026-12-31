"""Thư viện bệnh lý, tìm kiếm kết hợp, ICD, tài liệu và tra cứu triệu chứng."""

import pytest


def test_diseases_shape(client):
    data = client.get("/api/v1/diseases").json()
    assert data["total"] == len(data["items"]) > 0
    first = data["items"][0]
    assert {"id", "name", "english_name", "category", "summary"} <= set(first)


def test_diseases_filter_by_keyword(client):
    data = client.get("/api/v1/diseases", params={"q": "vảy nến"}).json()
    assert data["items"]
    assert any("vảy nến" in item["name"].lower() for item in data["items"])


def test_diseases_unknown_keyword_returns_empty(client):
    data = client.get("/api/v1/diseases", params={"q": "zzzkhongtontai"}).json()
    assert data["items"] == []


@pytest.mark.parametrize("query", ["chàm", "cham", "Psoriasis", "MỤN TRỨNG CÁ"])
def test_library_search_accent_and_language_insensitive(client, query):
    data = client.get("/api/v1/library/search", params={"q": query}).json()
    assert data["total"] > 0, query


def test_library_search_pagination(client):
    page1 = client.get("/api/v1/library/search", params={"page_size": 5}).json()
    page2 = client.get("/api/v1/library/search", params={"page_size": 5, "page": 2}).json()
    assert len(page1["items"]) == 5
    assert {i["id"] for i in page1["items"]}.isdisjoint({i["id"] for i in page2["items"]})


def test_library_search_sort_options(client):
    for sort in ("name", "updated"):
        assert client.get("/api/v1/library/search", params={"sort": sort}).status_code == 200
    assert client.get("/api/v1/library/search", params={"sort": "bad"}).status_code == 422


def test_library_search_rejects_oversized_page(client):
    assert client.get("/api/v1/library/search", params={"page_size": 1000}).status_code == 422


def test_disease_detail_has_sources(client):
    disease_id = client.get("/api/v1/diseases").json()["items"][0]["id"]
    detail = client.get(f"/api/v1/diseases/{disease_id}").json()
    assert detail["details"]


@pytest.mark.parametrize("bad", ["abc", "-1", "0", "99999999999999999999"])
def test_disease_detail_bad_ids(client, bad):
    assert client.get(f"/api/v1/diseases/{bad}").status_code in {404, 422}


def test_icd_endpoints(client):
    assert client.get("/api/v1/icd/summary").status_code == 200
    data = client.get("/api/v1/icd", params={"q": "da"}).json()
    assert {"items", "total"} <= set(data)
    assert client.get("/api/v1/icd/999999999").status_code == 404

    # Người đọc được dẫn tới trang ICD-11 chính thức, không phải trang bản nháp của WHO.
    from app.modules.library.icd.urls import official_url

    draft = "https://icd.who.int/dev11/l-m/en#/http%3A%2F%2Fid.who.int%2Ficd%2Fentity%2F1208294714"
    official = "https://icd.who.int/browse/latest-release/mms/en#1208294714"
    assert official_url(draft) == official
    assert official_url(draft + "%2Fmms%2Funspecified") == official + "/unspecified"
    for other in ("", "https://icd.who.int/", official, "https://www.nhs.uk/conditions/psoriasis/"):
        assert official_url(other) == other


def test_public_documents_only_published(client):
    docs = client.get("/api/v1/documents").json()
    assert docs
    assert all(doc["source_url"].startswith("https://") for doc in docs if doc.get("source_url"))
    # Cột nối tài liệu với phiên bản có chỉ mục; CSDL cũ còn thiếu thì được tạo khi khởi động.
    from sqlalchemy import text

    from app.database.connection import engine
    from app.database.migrations.indexes import ensure_indexes

    assert ensure_indexes(engine) == []
    with engine.begin() as connection:
        connection.execute(text("DROP INDEX ix_tbldocument_versions_document_id"))
    assert ensure_indexes(engine) == ["ix_tbldocument_versions_document_id"]


def test_symptoms_have_specialties(client):
    symptoms = client.get("/api/v1/symptoms").json()
    assert all({"id", "name", "specialties"} <= set(s) for s in symptoms)


def test_symptom_search_ranks_matching_topics(client):
    itch = next(s for s in client.get("/api/v1/symptoms").json() if s["name"] == "Ngứa")
    data = client.post("/api/v1/search/symptoms", json={"symptoms": [{"id": itch["id"]}]}).json()
    items = data["items"] if isinstance(data, dict) else data
    assert items


def test_symptom_search_validation(client):
    symptoms = client.get("/api/v1/symptoms").json()
    sid = symptoms[0]["id"]
    duplicate = {"symptoms": [{"id": sid}, {"id": sid}]}
    assert client.post("/api/v1/search/symptoms", json=duplicate).status_code == 422
    unknown = {"symptoms": [{"id": "khong-co"}]}
    assert client.post("/api/v1/search/symptoms", json=unknown).status_code == 422
    only_absent = {"symptoms": [{"id": sid, "presence": "absent"}]}
    assert client.post("/api/v1/search/symptoms", json=only_absent).status_code == 422


def test_icd_draft_is_not_public(client, admin):
    """Mục ICD: bản nháp của biên tập viên không hiện ở trang công khai; xuất bản thì hiện."""
    import json

    from app.database.connection import SessionLocal
    from app.database.models import Disease, DocumentVersion, MedicalDocument

    source = {"class_kind": "category", "title": "Draft leak entry", "chapter_no": "14", "code": "EZ01",
              "linearization_uri": "", "browser_url": "https://icd.who.int/"}
    with SessionLocal() as db:
        row = Disease(name="Mục thử lộ nháp", english_name=source["title"], category="Bệnh da", summary="x",
                      details="x", risk_factors="", prevention="", review_status="icd_classification",
                      aliases=["article-columns:v1", "chapter:14", "kind:category"])
        db.add(row)
        db.flush()
        document = MedicalDocument(slug=f"library-source-{row.id}", disease_id=row.id, title="x", publisher="WHO",
                                   source_url="https://icd.who.int/", usage_note="x", published=False)
        db.add(document)
        db.flush()
        content = json.dumps({"source": source})
        db.add(DocumentVersion(document_id=document.id, version=1, title="x", publisher="WHO", source_url="",
                               usage_note="x", content=content, checksum="0" * 64))
        db.commit()
        entry = row.id
    article = {"name": "Tên bản nháp", "english_name": "Draft leak entry", "category": "Nhóm nháp",
               "summary": "Nội dung nháp bí mật.", "details": "Nội dung nháp bí mật.", "risk_factors": "Không có",
               "prevention": "Không có", "symptom_ids": [], "source_title": "Nguồn thử",
               "source_url": "https://example.org/nguon"}

    def store(published):
        version = client.get(f"/api/v1/admin/library/{entry}").json()["version"]
        saved = client.put(f"/api/v1/admin/diseases/{entry}", headers={"X-CSRF-Token": admin[1]},
                           json={**article, "published": published, "expected_version": version})
        assert saved.status_code == 200, saved.text
        return client.get(f"/api/v1/icd/{entry}")

    hidden = store(False)
    assert hidden.status_code == 200
    assert "nháp" not in hidden.text
    assert client.get(f"/api/v1/admin/library/{entry}").json()["summary"] == article["summary"]
    assert "Nội dung nháp bí mật." in store(True).text


def test_icd_summary_is_cached(client, monkeypatch):
    import app.modules.library.icd.routes as icd_routes

    first = client.get("/api/v1/icd/summary")
    assert first.status_code == 200
    monkeypatch.setattr(icd_routes, "build_summary", lambda db: pytest.fail("không được dựng lại"))
    assert client.get("/api/v1/icd/summary").json() == first.json()
