"""Quản trị: tài khoản, bài viết, tài liệu và phiên bản, nhãn ảnh, thống kê, nhật ký."""

import io
import json
import random

from PIL import Image


ARTICLE = {
    "name": "Bệnh kiểm thử quản trị",
    "english_name": "Admin test disease",
    "category": "Da liễu",
    "summary": "Tóm tắt bài kiểm thử dành cho quản trị viên.",
    "details": "Nội dung tổng quan đủ dài cho bài kiểm thử.",
    "risk_factors": "Không có",
    "prevention": "Không có",
    "published": False,
    "symptom_ids": [],
    "source_title": "Nguồn kiểm thử",
    "source_url": "https://example.org/nguon",
}


def test_admin_reads(client, admin):
    for path in ["/api/v1/admin/users", "/api/v1/admin/diseases", "/api/v1/admin/library",
                 "/api/v1/admin/statistics", "/api/v1/admin/audit-logs",
                 "/api/v1/admin/documents", "/api/v1/admin/documents-page",
                 "/api/v1/admin/image-records"]:
        assert client.get(path).status_code == 200, path


def test_admin_library_filters(client, admin):
    for status in ["", "pending", "published", "draft"]:
        response = client.get("/api/v1/admin/library", params={"status": status})
        assert response.status_code == 200, status


def test_create_edit_publish_article(client, admin):
    _, csrf = admin
    headers = {"X-CSRF-Token": csrf}
    created = client.post("/api/v1/admin/diseases", json=ARTICLE, headers=headers)
    assert created.status_code == 201, created.text
    disease_id = created.json()["id"]
    # Draft is hidden from the public library.
    assert client.get(f"/api/v1/diseases/{disease_id}").status_code == 404
    symptom = client.get("/api/v1/symptoms").json()[0]["id"]
    edited = client.put(f"/api/v1/admin/diseases/{disease_id}", headers=headers,
                        json={**ARTICLE, "published": True, "symptom_ids": [symptom],
                              "expected_version": created.json()["version"]})
    assert edited.status_code == 200, edited.text
    public = client.get(f"/api/v1/diseases/{disease_id}")
    assert public.status_code == 200
    assert public.json()["name"] == ARTICLE["name"]
    actions = [log["action"] for log in client.get("/api/v1/admin/audit-logs").json()]
    assert actions  # every editorial action is logged


def test_article_edit_conflict(client, admin):
    """Hai quản trị viên mở cùng một bài: người lưu sau bị báo, không ghi đè bản vừa lưu."""
    headers = {"X-CSRF-Token": admin[1]}
    created = client.post("/api/v1/admin/diseases", json=ARTICLE, headers=headers).json()
    url, opened = f"/api/v1/admin/diseases/{created['id']}", created["version"]
    first = client.put(url, headers=headers, json={**ARTICLE, "summary": "Bản của người lưu trước.",
                                                   "expected_version": opened})
    assert first.status_code == 200 and first.json()["version"] == opened + 1
    second = client.put(url, headers=headers, json={**ARTICLE, "summary": "Bản của người lưu sau.",
                                                    "expected_version": opened})
    assert second.status_code == 409
    current = client.get(f"/api/v1/admin/library/{created['id']}").json()
    assert current["summary"] == "Bản của người lưu trước."
    assert client.put(url, headers=headers, json=ARTICLE).status_code == 422  # thiếu phiên bản


def test_icd_entry_edit_conflict(client, admin):
    """Mục ICD có phiên bản riêng của phần biên tập: lưu hai lần liên tiếp được, bản cũ bị từ chối."""
    from app.database.connection import SessionLocal
    from app.database.models import Disease

    headers = {"X-CSRF-Token": admin[1]}
    source = {"class_kind": "category", "title": "ICD test entry", "chapter_no": "14",
              "linearization_uri": "", "browser_url": "https://icd.who.int/"}
    with SessionLocal() as db:
        row = Disease(name="Mục ICD kiểm thử", english_name="ICD test entry", category="ICD", summary="",
                      details=json.dumps(source), risk_factors="", prevention="", aliases=[], review_status="icd_classification")
        db.add(row)
        db.commit()
        entry = row.id
    opened = client.get(f"/api/v1/admin/library/{entry}").json()["version"]
    for _ in range(2):
        version = client.get(f"/api/v1/admin/library/{entry}").json()["version"]
        saved = client.put(f"/api/v1/admin/diseases/{entry}", headers=headers,
                           json={**ARTICLE, "expected_version": version})
        assert saved.status_code == 200, saved.text
    stale = client.put(f"/api/v1/admin/diseases/{entry}", headers=headers,
                       json={**ARTICLE, "expected_version": opened})
    assert stale.status_code == 409


def test_article_validation(client, admin):
    _, csrf = admin
    headers = {"X-CSRF-Token": csrf}
    bad_url = client.post("/api/v1/admin/diseases", headers=headers,
                          json={**ARTICLE, "source_url": "http://insecure.example"})
    assert bad_url.status_code == 422
    bad_symptom = client.post("/api/v1/admin/diseases", headers=headers,
                              json={**ARTICLE, "symptom_ids": ["khong-co"]})
    assert bad_symptom.status_code == 422


def test_documents_versioning_and_conflict(client, admin):
    _, csrf = admin
    headers = {"X-CSRF-Token": csrf}
    disease_id = client.get("/api/v1/diseases").json()["items"][0]["id"]
    doc = {"disease_id": disease_id, "title": "Tài liệu kiểm thử", "publisher": "Nhóm 6",
           "source_url": "https://example.org/tai-lieu", "usage_note": "Chỉ dùng kiểm thử",
           "content": "Nội dung tài liệu kiểm thử đủ dài.", "published": False}
    created = client.post("/api/v1/admin/documents", json=doc, headers=headers)
    assert created.status_code == 201, created.text
    doc_id = created.json()["id"]
    assert client.put(f"/api/v1/admin/documents/{doc_id}", json=doc,
                      headers=headers).status_code == 422  # missing expected_version
    updated = client.put(f"/api/v1/admin/documents/{doc_id}", headers=headers,
                         json={**doc, "content": "Nội dung đã sửa đủ dài cho kiểm thử.",
                               "expected_version": 1})
    assert updated.status_code == 200, updated.text
    stale = client.put(f"/api/v1/admin/documents/{doc_id}", headers=headers,
                       json={**doc, "expected_version": 1})
    assert stale.status_code == 409
    versions = client.get(f"/api/v1/admin/documents/{doc_id}/versions").json()
    assert len(versions) == 2


def test_change_role_and_self_protection(client, admin):
    email, csrf = admin
    headers = {"X-CSRF-Token": csrf}
    users = client.get("/api/v1/admin/users").json()
    me = next(u for u in users if u["email"] == email)
    demote_self = client.put(f"/api/v1/admin/users/{me['id']}", headers=headers,
                             json={"name": "Tôi", "role": "user"})
    assert demote_self.status_code == 422
    other = next(u for u in users if u["email"] != email)
    promoted = client.put(f"/api/v1/admin/users/{other['id']}", headers=headers,
                          json={"name": other["name"], "role": "admin"})
    assert promoted.status_code == 200 and promoted.json()["role"] == "admin"
    client.put(f"/api/v1/admin/users/{other['id']}", headers=headers,
               json={"name": other["name"], "role": "user"})


def test_admin_confirms_image_label(client, admin):
    _, csrf = admin
    headers = {"X-CSRF-Token": csrf}
    rng = random.Random(42)
    image = Image.new("RGB", (300, 300))
    image.putdata([(170 + rng.randint(-40, 40), 110 + rng.randint(-30, 30), 95) for _ in range(90000)])
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    saved = client.post("/api/v1/images/analyze", headers=headers,
                        files={"file": ("a.png", stream.getvalue(), "image/png")},
                        data={"save_image": "true", "allow_external_ai": "false"})
    assert saved.status_code == 200, saved.text
    record_id = saved.json()["image_record_id"]
    assert record_id
    from app.modules.library.specialties import supports_photo
    from app.database.connection import SessionLocal
    from app.database.models import Disease
    from sqlalchemy import select
    with SessionLocal() as db:
        topics = db.scalars(select(Disease).where(Disease.published == True))
        photo_id = next(t.id for t in topics if supports_photo(t))
    labeled = client.put(f"/api/v1/admin/image-records/{record_id}", headers=headers,
                         json={"disease_id": str(photo_id), "is_reference": True})
    assert labeled.status_code == 200, labeled.text
    assert labeled.json()["label_status"] == "confirmed"
    no_topic = client.put(f"/api/v1/admin/image-records/{record_id}", headers=headers,
                          json={"disease_id": None, "is_reference": True})
    assert no_topic.status_code == 422


def test_user_cannot_reach_any_admin_endpoint(client, user):
    _, csrf = user
    headers = {"X-CSRF-Token": csrf}
    assert client.post("/api/v1/admin/diseases", json=ARTICLE, headers=headers).status_code == 403
    assert client.put("/api/v1/admin/users/1", headers=headers,
                      json={"name": "x", "role": "admin"}).status_code == 403
    assert client.get("/api/v1/admin/image-records").status_code == 403
