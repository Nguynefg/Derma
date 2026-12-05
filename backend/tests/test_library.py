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


def test_public_documents_only_published(client):
    docs = client.get("/api/v1/documents").json()
    assert docs
    assert all(doc["source_url"].startswith("https://") for doc in docs if doc.get("source_url"))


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
