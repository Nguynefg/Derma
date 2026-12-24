"""Hàng ảnh chờ duyệt của admin: danh sách, duyệt chủ đề chưa xuất bản, xóa và xóa hàng loạt."""

import uuid
from datetime import timedelta

import pytest
from PIL import Image
from sqlalchemy import select

from app.database.connection import SessionLocal
from app.database.models import Disease, ImageRecord, now
from app.modules.images.article_draft import DRAFT_TAG
from app.modules.images.image_store import image_path, purge_stale_review_images, store_image
from app.modules.library.specialties import supports_photo


def make_topic(review_status="ai_proposed", published=False, aliases=None):
    name = f"Chủ đề kiểm thử {uuid.uuid4().hex[:8]}"
    with SessionLocal() as db:
        topic = Disease(
            name=name, english_name=name, category="Da liễu", summary="Tóm tắt kiểm thử.",
            details="Chi tiết kiểm thử.", risk_factors="", prevention="",
            aliases=aliases or [], published=published, review_status=review_status,
        )
        db.add(topic)
        db.commit()
        return topic.id


def photo_topic_id():
    with SessionLocal() as db:
        topics = db.scalars(select(Disease).where(Disease.published == True))  # noqa: E712
        return next(t.id for t in topics if supports_photo(t))


def review_image(disease_id=None, seed=0):
    """Ảnh hệ thống gửi duyệt (không thuộc tài khoản nào), có thể kèm nhãn gợi ý."""
    image = Image.new("RGB", (64, 64), (150 + seed % 100, 110, 90))
    with SessionLocal() as db:
        record = store_image(image, "clinical", None, db)
        record.disease_id = disease_id
        db.commit()
        return record.id, record.file_uuid


def exists(record_id):
    with SessionLocal() as db:
        return db.get(ImageRecord, record_id) is not None


@pytest.fixture
def headers(admin):
    return {"X-CSRF-Token": admin[1]}


def test_admin_queue_lists_only_labeled_images(client, headers):
    labeled, _ = review_image(photo_topic_id(), seed=1)
    unlabeled, _ = review_image(None, seed=2)
    ids = {item["id"] for item in client.get("/api/v1/admin/image-records").json()}
    assert str(labeled) in ids
    assert str(unlabeled) not in ids


def test_queue_item_reports_topic_state(client, headers):
    topic = make_topic(aliases=[DRAFT_TAG])
    record_id, _ = review_image(topic, seed=3)
    item = next(i for i in client.get("/api/v1/admin/image-records").json() if i["id"] == str(record_id))
    assert item["owner"] == "review"
    assert item["disease_review_status"] == "ai_proposed"
    assert item["disease_ai_draft"] is True
    assert item["is_reference"] is False


def test_approve_unpublished_ai_topic(client, headers):
    topic = make_topic()
    record_id, _ = review_image(topic, seed=4)
    response = client.put(f"/api/v1/admin/image-records/{record_id}", headers=headers,
                          json={"disease_id": str(topic), "is_reference": True})
    assert response.status_code == 200, response.text
    assert response.json()["is_reference"] is True


def test_icd_entry_cannot_be_reference_label(client, headers):
    icd = make_topic(review_status="icd_classification")
    record_id, _ = review_image(photo_topic_id(), seed=5)
    response = client.put(f"/api/v1/admin/image-records/{record_id}", headers=headers,
                          json={"disease_id": str(icd), "is_reference": True})
    assert response.status_code == 422


def test_bulk_delete_skips_unlabeled_private_images(client, headers):
    first, first_file = review_image(photo_topic_id(), seed=6)
    second, _ = review_image(photo_topic_id(), seed=7)
    unlabeled, unlabeled_file = review_image(None, seed=8)
    response = client.post("/api/v1/admin/image-records/delete", headers=headers,
                           json={"ids": [str(first), str(second), str(unlabeled)]})
    assert response.status_code == 200, response.text
    assert not exists(first) and not exists(second)
    assert not image_path(first_file).exists()
    assert exists(unlabeled) and image_path(unlabeled_file).exists()


@pytest.mark.parametrize("payload", [{"ids": []}, {"ids": [str(i) for i in range(501)]}])
def test_bulk_delete_validates_size(client, headers, payload):
    response = client.post("/api/v1/admin/image-records/delete", headers=headers, json=payload)
    assert response.status_code == 422


def test_admin_deletes_single_review_image(client, headers):
    record_id, file_uuid = review_image(photo_topic_id(), seed=9)
    response = client.delete(f"/api/v1/images/records/{record_id}", headers=headers)
    assert response.status_code == 204
    assert not exists(record_id) and not image_path(file_uuid).exists()


def test_ai_draft_endpoint_rules(client, headers, monkeypatch):
    published = client.post(f"/api/v1/admin/diseases/{photo_topic_id()}/ai-draft", headers=headers)
    assert published.status_code == 422
    drafted = make_topic(aliases=[DRAFT_TAG])
    exists_response = client.post(f"/api/v1/admin/diseases/{drafted}/ai-draft", headers=headers)
    assert exists_response.json() == {"status": "exists"}
    import app.modules.images.routes as routes
    monkeypatch.setattr(routes, "write_draft", lambda disease_id: False)
    failed = client.post(f"/api/v1/admin/diseases/{make_topic()}/ai-draft", headers=headers)
    assert failed.status_code == 502


def test_regular_user_cannot_manage_queue(client, user):
    headers = {"X-CSRF-Token": user[1]}
    record_id, _ = review_image(photo_topic_id(), seed=10)
    assert client.get("/api/v1/admin/image-records").status_code == 403
    assert client.post("/api/v1/admin/image-records/delete", headers=headers,
                       json={"ids": [str(record_id)]}).status_code == 403
    assert client.post(f"/api/v1/admin/diseases/{make_topic()}/ai-draft",
                       headers=headers).status_code == 403
    assert client.delete(f"/api/v1/images/records/{record_id}", headers=headers).status_code == 404
    assert exists(record_id)


def test_stale_review_images_are_purged():
    stale, stale_file = review_image(photo_topic_id(), seed=11)
    fresh, _ = review_image(photo_topic_id(), seed=12)
    with SessionLocal() as db:
        db.get(ImageRecord, stale).created_at = now() - timedelta(days=31)
        db.commit()
        assert purge_stale_review_images(db) >= 1
    assert not exists(stale) and not image_path(stale_file).exists()
    assert exists(fresh)


def test_proposal_reuses_article_known_by_another_name():
    """Gemini ghi "Nodular prurigo (Sẩn ngứa cục)" phải về bài có sẵn, không tạo chủ đề trùng."""
    from app.modules.assistant.external import ProposedDisease
    from app.modules.images.disease_proposals import find_existing

    def found(name, english):
        candidate = ProposedDisease(name=name, english_name=english, summary="Mô tả kiến thức chung về bệnh.")
        with SessionLocal() as db:
            row = find_existing(candidate, db)
            return row.english_name if row else None

    assert found("Nodular prurigo (Sẩn ngứa cục)", "Prurigo nodularis") == "Nodular prurigo"
    assert found("Sẩn ngứa cục", "Prurigo nodularis") == "Nodular prurigo"
    assert found("Vảy nến", "Psoriasis") == "Psoriasis"
    # Phần một từ trong ngoặc quá chung, và bệnh chưa có bài: vẫn là chủ đề mới.
    assert found("Bệnh hiếm gặp (chàm)", "Rare imaginary disease") is None
