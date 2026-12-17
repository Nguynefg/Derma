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
    monkeypatch.setattr(image_model, "score_image", lambda *_: ([best] + [(1 - best) / 9] * 9, None))

    result = image_model.analyze_with_model(None, "clinical", {"issues": []}, None)

    assert result["status"] == status
    assert bool(result.get("top_groups")) is names_shown
    assert ("Nhóm 0" in str(result)) is names_shown


@pytest.mark.parametrize("best, concern, shown", [(0.2, 0.5, True), (0.35, 0.5, True), (0.6, 0.5, True), (0.6, 0.1, False), (0.6, None, False)])
def test_doctor_advice_shown_at_every_confidence(monkeypatch, best, concern, shown):
    """Nghi tổn thương cần khám thì luôn nhắc, kể cả khi điểm quá thấp để nêu tên nhóm."""
    from types import SimpleNamespace

    import app.modules.images.image_model as image_model

    labels = [
        SimpleNamespace(label=f"g{i}", display_name=f"Nhóm {i}", disease_id=None, related_disease_ids=[])
        for i in range(10)
    ]
    card = SimpleNamespace(
        version="test", architecture="convnext_small", image_type="clinical", labels=labels,
        classification_unit="group", minimum_score=0.5, minimum_margin=0.0, usage_note="Chỉ để kiểm thử.",
        concern_score=0.13,
    )
    monkeypatch.setattr(image_model, "read_configuration", lambda: (card, None))
    monkeypatch.setattr(image_model, "score_image", lambda *_: ([best] + [(1 - best) / 9] * 9, concern))

    result = image_model.analyze_with_model(None, "clinical", {"issues": []}, None)

    assert ("see_doctor" in result) is shown


def test_two_networks_are_averaged_and_verified(tmp_path):
    """Hai mạng đoán chung: điểm là trung bình xác suất; tệp mạng thứ hai bị đổi thì không chạy."""
    torch = pytest.importorskip("torch")
    import hashlib
    import json

    import app.modules.images.image_model as image_model

    labels, diseases, manifest = ["a", "b", "c"], ["bcc", "acne"], "0" * 64
    sha = {}
    for name in ("best.pt", "second.pt"):
        torch.manual_seed(len(name))
        net = image_model.build_model("convnext_tiny", 5)
        torch.save({"state_dict": net.state_dict(), "labels": labels, "diseases": diseases, "input_size": 224,
                    "architecture": "convnext_tiny", "manifest_sha256": manifest}, tmp_path / name)
        sha[name] = hashlib.sha256((tmp_path / name).read_bytes()).hexdigest()
    report = {
        "labels": labels, "image_type": "clinical", "classification_unit": "group", "checkpoint_sha256": sha["best.pt"],
        "companion_sha256": [sha["second.pt"]], "dataset_manifest_sha256": manifest, "held_out_groups": 5,
        "macro_f1": 0.5, "balanced_accuracy": 0.5, "policy_selected_on": "validation",
        "validation_policy": {"minimum_score": 0.5, "minimum_margin": 0.0, "temperature": 1.0,
                              "companion_temperatures": [2.0], "concern_score": 0.2},
    }
    (tmp_path / "evaluation.json").write_text(json.dumps(report), encoding="utf-8")
    card = {
        "version": "two", "architecture": "convnext_tiny", "image_type": "clinical", "input_size": 224,
        "classification_unit": "group", "checkpoint": "best.pt", "checkpoint_sha256": sha["best.pt"],
        "dataset_manifest_sha256": manifest, "labels": [{"label": x} for x in labels], "minimum_score": 0.5,
        "minimum_margin": 0.0, "temperature": 1.0, "diseases": diseases, "concern_diseases": ["bcc"], "concern_score": 0.2,
        "companions": [{"checkpoint": "second.pt", "checkpoint_sha256": sha["second.pt"],
                        "architecture": "convnext_tiny", "temperature": 2.0}],
        "evaluation_report": "evaluation.json",
        "evaluation_sha256": hashlib.sha256((tmp_path / "evaluation.json").read_bytes()).hexdigest(),
        "reviewed_for_research": True, "reviewed_by": "test", "usage_note": "Chỉ để kiểm thử tự động.",
    }
    (tmp_path / "model-card.json").write_text(json.dumps(card), encoding="utf-8")
    config = image_model.read_configuration(tmp_path / "model-card.json")
    image = Image.open(io.BytesIO(skin_like_png(3)))

    groups, concern = image_model.score_image(image, *config)

    expected, expected_concern = 0, 0
    with torch.inference_mode():
        for net, transform, temperature in image_model.runtimes_for(*config):
            logits = net(transform(image).unsqueeze(0))[0]
            expected = expected + torch.softmax(logits[:3] / temperature, 0) / 2
            expected_concern += torch.softmax(logits[3:], 0)[0].item() / 2
    assert groups == pytest.approx(expected.tolist(), abs=1e-5) and sum(groups) == pytest.approx(1)
    assert concern == pytest.approx(expected_concern, abs=1e-5)

    (tmp_path / "second.pt").write_bytes(b"changed")
    with pytest.raises(ValueError):
        image_model.read_configuration(tmp_path / "model-card.json")
    image_model.load_runtime.cache_clear()


def test_chat_reply_lists_groups_and_doctor_advice(client, calls, monkeypatch):
    monkeypatch.setattr(routes, "analyze_with_model", lambda *_: {
        "status": "insufficient_confidence", "message": "Có thể là:",
        "top_groups": [{"label": x, "name": x, "score": 0.3, "related_articles": []} for x in ("Nhóm A", "Nhóm B")],
        "see_doctor": {"title": "Nên đi khám da liễu sớm", "message": "Lý do."}})
    reply = client.post("/api/v1/chat/image", files={"file": ("a.png", skin_like_png(9), "image/png")}).json()["reply"]
    assert "Nên đi khám da liễu sớm" in reply and "- Nhóm A" in reply and "- Nhóm B" in reply
