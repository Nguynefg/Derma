"""Image flow: library first, Gemini only with consent, save + suggested label for signed-in users."""

import io
import random

import pytest
from PIL import Image
from sqlalchemy import select

import app.modules.images.disease_proposals as disease_proposals
import app.modules.images.routes as routes
from app.database.connection import SessionLocal
from app.database.models import Disease, ImageRecord
from app.modules.images.image_scope import ScopeAnswer


def skin_like_png(seed):
    rng = random.Random(seed)
    image = Image.new("RGB", (320, 320))
    image.putdata(
        [(180 + rng.randint(-40, 40), 120 + rng.randint(-30, 30), 100 + rng.randint(-30, 30))
         for _ in range(320 * 320)]
    )
    stream = io.BytesIO()
    image.save(stream, format="PNG")
    return stream.getvalue()


@pytest.fixture
def calls(monkeypatch):
    """Replace Gemini and the local model with controllable fakes."""
    state = {"scope": 0, "external": 0, "model_status": "insufficient_confidence", "proposal": None}

    def fake_scope(image):
        state["scope"] += 1
        return ScopeAnswer(scope="skin", reason="Ảnh da rõ.")

    def fake_model(image, image_type, quality, db):
        return {"status": state["model_status"], "message": "local"}

    def fake_external(question, history=None, image_context=None, image=None):
        state["external"] += 1
        result = {"status": "external_observation", "reply": "Mô tả từ Gemini", "external_sources": []}
        if state["proposal"]:
            result["proposed_disease"] = state["proposal"]
        return result

    monkeypatch.setattr(routes, "verify_skin_scope", fake_scope)
    monkeypatch.setattr(routes, "analyze_with_model", fake_model)
    monkeypatch.setattr(routes, "external_answer", fake_external)
    # Không chạy luồng nền viết bài nháp bằng Gemini; chỉ ghi lại chủ đề được yêu cầu.
    state["drafts"] = []
    monkeypatch.setattr(disease_proposals, "start_draft", state["drafts"].append)
    return state


def analyze(client, png, consent, save=False, csrf=None):
    return client.post(
        "/api/v1/images/analyze",
        files={"file": ("skin.png", png, "image/png")},
        data={"analysis_mode": "ai", "allow_external_ai": str(consent).lower(),
              "save_image": str(save).lower()},
        headers={"X-CSRF-Token": csrf} if csrf else {},
    )


def published_disease():
    """A published dermatology topic that accepts ordinary photos."""
    with SessionLocal() as db:
        topics = db.scalars(select(Disease).where(Disease.published == True))
        return next(t for t in topics if routes.supports_photo(t))


def test_without_consent_runs_local_model_only(client, calls):
    client.cookies.clear()
    response = analyze(client, skin_like_png(1), consent=False)
    assert response.status_code == 200, response.text
    data = response.json()
    assert calls["scope"] == 0 and calls["external"] == 0
    assert data["status"] == "insufficient_confidence"
    assert data["fallback"]["status"] == "consent_required"


@pytest.mark.parametrize("consent", [None, "false"])
def test_chat_image_without_consent_stays_local(client, calls, consent):
    client.cookies.clear()
    response = client.post(
        "/api/v1/chat/image",
        files={"file": ("skin.png", skin_like_png(7), "image/png")},
        data={"question": "Ảnh này là gì?", **({"allow_external_ai": consent} if consent else {})},
    )
    assert response.status_code == 200, response.text
    assert calls["scope"] == 0 and calls["external"] == 0
    assert response.json()["image_context"]["external"] is False


def test_model_unavailable_falls_back_to_gemini(client, calls):
    client.cookies.clear()
    calls["model_status"] = "model_unavailable"
    data = analyze(client, skin_like_png(2), consent=True).json()
    assert calls["external"] == 1
    assert data["fallback"] == {"status": "used", "reason": "model_unavailable"}
    assert data["external_result"]["reply"] == "Mô tả từ Gemini"


def review_record(disease_id):
    with SessionLocal() as db:
        return db.scalar(select(ImageRecord).where(
            ImageRecord.user_id.is_(None), ImageRecord.disease_id == int(disease_id)))


def test_guest_new_topic_goes_to_review_queue(client, calls):
    """Khách không lưu ảnh vào tài khoản, nhưng ảnh có nhãn gợi ý được gửi admin duyệt."""
    client.cookies.clear()
    calls["proposal"] = {"name": "Bệnh thử nghiệm khách", "english_name": "Guest test disease",
                         "summary": "Mô tả kiến thức chung về một bệnh dùng cho kiểm thử."}
    data = analyze(client, skin_like_png(3), consent=True).json()
    assert data["stored"] is False and data["image_record_id"] is None
    proposal = data["disease_proposal"]
    assert proposal["status"] == "pending_review" and proposal["image_labeled"] is True
    assert data["submitted_for_review"] is True
    with SessionLocal() as db:
        topic = db.get(Disease, int(proposal["disease_id"]))
        assert topic.published is False and topic.review_status == "ai_proposed"
    record = review_record(proposal["disease_id"])
    assert record is not None and record.is_reference is False
    assert record.consent_version == "image-review-v1"
    assert calls["drafts"] == [int(proposal["disease_id"])]


def test_guest_gets_existing_library_topic(client, calls):
    client.cookies.clear()
    disease = published_disease()
    calls["proposal"] = {"name": disease.name, "english_name": disease.english_name,
                         "summary": "Mô tả kiến thức chung về bệnh dùng cho kiểm thử."}
    data = analyze(client, skin_like_png(4), consent=True).json()
    assert data["disease_proposal"]["status"] == "already_exists"
    assert str(data["disease_proposal"]["disease_id"]) == str(disease.id)
    assert data["disease_proposal"]["image_labeled"] is True
    assert review_record(disease.id) is not None
    assert calls["drafts"] == []  # bài đã xuất bản thì không viết nháp


def test_signed_in_new_topic_saves_image_with_suggested_label(client, user, calls):
    _, csrf = user
    calls["proposal"] = {"name": "Bệnh thử nghiệm mới", "english_name": "Brand new test disease",
                         "summary": "Mô tả kiến thức chung về một bệnh dùng cho kiểm thử."}
    data = analyze(client, skin_like_png(5), consent=True, save=True, csrf=csrf).json()
    assert data["stored"] is True
    proposal = data["disease_proposal"]
    assert proposal["status"] == "pending_review" and proposal["image_labeled"] is True
    records = client.get("/api/v1/images/records").json()
    saved = next(r for r in records if r["id"] == data["image_record_id"])
    assert str(saved["disease_id"]) == str(proposal["disease_id"])
    assert saved["label_status"] == "suggested"
    assert saved["is_reference"] is False
    with SessionLocal() as db:
        assert db.get(Disease, int(proposal["disease_id"])).published is False


def test_signed_in_existing_topic_labels_image(client, user, calls):
    _, csrf = user
    disease = published_disease()
    calls["proposal"] = {"name": disease.name, "english_name": disease.english_name,
                         "summary": "Mô tả kiến thức chung về bệnh dùng cho kiểm thử."}
    data = analyze(client, skin_like_png(6), consent=True, save=True, csrf=csrf).json()
    assert data["disease_proposal"]["status"] == "already_exists"
    with SessionLocal() as db:
        record = db.get(ImageRecord, int(data["image_record_id"]))
        assert record.disease_id == disease.id and record.is_reference is False


def test_confirmed_reference_image_matches_without_gemini(client, user, calls):
    _, csrf = user
    png = skin_like_png(7)
    data = analyze(client, png, consent=False, save=True, csrf=csrf).json()
    disease = published_disease()
    with SessionLocal() as db:  # simulate an administrator confirming the label
        record = db.get(ImageRecord, int(data["image_record_id"]))
        record.disease_id, record.is_reference = disease.id, True
        db.commit()
    client.cookies.clear()
    result = analyze(client, png, consent=True).json()
    assert result["status"] == "research_result"
    assert result["method"] == "exact-reference-v1"
    assert str(result["candidates"][0]["disease_id"]) == str(disease.id)
    assert calls["external"] == 0 and calls["scope"] == 0


@pytest.mark.parametrize(
    "best, status, names_shown",
    [(0.27, "insufficient_confidence", False), (0.35, "insufficient_confidence", True), (0.6, "group_result", True)],
)
def test_very_low_scores_never_name_a_group(monkeypatch, best, status, names_shown):
    """Điểm quá thấp thì không nêu tên nhóm bệnh nào, kể cả dạng "có thể là"."""
    from types import SimpleNamespace

    import app.modules.images.image_model as image_model

    labels = [
        SimpleNamespace(label=f"g{i}", display_name=f"Nhóm {i}", disease_id=None, related_disease_ids=[])
        for i in range(10)
    ]
    card = SimpleNamespace(
        version="test", architecture="convnext_tiny", image_type="clinical", labels=labels,
        classification_unit="group", minimum_score=0.4, minimum_margin=0.0, usage_note="Chỉ để kiểm thử.",
    )
    monkeypatch.setattr(image_model, "read_configuration", lambda: (card, None))
    monkeypatch.setattr(image_model, "score_image", lambda *_: [best] + [(1 - best) / 9] * 9)

    result = image_model.analyze_with_model(None, "clinical", {"issues": []}, None)

    assert result["status"] == status
    assert bool(result.get("top_groups")) is names_shown
    assert ("Nhóm 0" in str(result)) is names_shown
