"""Bài nháp AI cho chủ đề AI đề xuất: chỉ viết một lần, không ghi đè bản admin, có nguồn."""

import json
import uuid

import pytest
from sqlalchemy import select

import app.modules.images.article_draft as article_draft
from app.database.connection import SessionLocal
from app.database.models import ArticleGuide, Disease, Reference

DRAFT = {
    "summary": "Bệnh kiểm thử là tình trạng da dùng cho kiểm thử.",
    "details": "Da nổi mảng đỏ, có vảy, ngứa nhẹ và kéo dài vài tuần.",
    "risk_factors": "Da khô.",
    "prevention": "",
    "aka": ["Tên khác kiểm thử", "  "],
    "sites": ["mat", "not-a-site", "mat"],
    "doctor": "Đi khám khi lan rộng.",
    "care": "Giữ da sạch.",
    "contagion": "Không lây từ người sang người.",
}
SOURCES = [{"title": "NHS", "url": "https://www.nhs.uk/conditions/test"},
           {"title": "dermnetnz.org", "url": "https://vertexaisearch.cloud.google.com/redirect/abc"}]


def make_topic(**overrides):
    name = f"Draft test {uuid.uuid4().hex[:8]}"
    values = dict(name=name, english_name=name, category="Da liễu", summary="Đề xuất.",
                  details="Đề xuất.", risk_factors="", prevention="", aliases=[],
                  published=False, review_status="ai_proposed")
    values.update(overrides)
    with SessionLocal() as db:
        topic = Disease(**values)
        db.add(topic)
        db.commit()
        return topic.id


@pytest.fixture
def gemini(monkeypatch):
    calls = []

    def fake_generate(instructions, parts, schema=None, grounding=False, **kwargs):
        calls.append("research" if grounding else "write")
        if grounding:
            return {"reply": "Ghi chú nghiên cứu.", "external_sources": list(SOURCES)}
        return json.dumps(DRAFT, ensure_ascii=False)

    monkeypatch.setattr(article_draft, "generate", fake_generate)
    return calls


def test_writes_draft_with_guide_and_sources(gemini):
    topic = make_topic()
    assert article_draft.write_draft(topic) is True
    assert gemini == ["research", "write"]
    with SessionLocal() as db:
        disease = db.get(Disease, topic)
        assert disease.summary == DRAFT["summary"]
        assert disease.prevention.startswith("Chưa bổ sung")  # mục trống có câu giữ chỗ
        assert article_draft.DRAFT_TAG in disease.aliases
        assert disease.published is False
        guide = db.get(ArticleGuide, topic).data
        assert guide["aka"] == ["Tên khác kiểm thử"]
        assert guide["sites"] == ["mat"]  # bỏ khóa lạ và trùng
        refs = list(db.scalars(select(Reference).where(Reference.disease_id == topic)))
        assert {r.publisher for r in refs} == {"www.nhs.uk", "dermnetnz.org"}


def test_draft_written_only_once(gemini):
    topic = make_topic()
    assert article_draft.write_draft(topic) is True
    assert article_draft.write_draft(topic) is False
    assert gemini == ["research", "write"]


@pytest.mark.parametrize("overrides", [
    {"published": True},
    {"review_status": "editor_reviewed"},
    {"review_status": "icd_classification"},
])
def test_only_unpublished_ai_topics(gemini, overrides):
    assert article_draft.write_draft(make_topic(**overrides)) is False
    assert gemini == []


def test_admin_edit_during_generation_is_kept(monkeypatch):
    topic = make_topic()

    def fake_generate(instructions, parts, schema=None, grounding=False, **kwargs):
        if grounding:
            return {"reply": "Ghi chú.", "external_sources": list(SOURCES)}
        with SessionLocal() as db:  # admin biên soạn xong trong lúc AI đang viết
            disease = db.get(Disease, topic)
            disease.review_status, disease.summary = "editor_reviewed", "Bản admin."
            db.commit()
        return json.dumps(DRAFT, ensure_ascii=False)

    monkeypatch.setattr(article_draft, "generate", fake_generate)
    assert article_draft.write_draft(topic) is False
    with SessionLocal() as db:
        assert db.get(Disease, topic).summary == "Bản admin."


def test_no_sources_no_draft(monkeypatch):
    monkeypatch.setattr(article_draft, "generate",
                        lambda *a, **k: {"reply": "Không tìm thấy.", "external_sources": []})
    topic = make_topic()
    assert article_draft.write_draft(topic) is False
    with SessionLocal() as db:
        assert article_draft.DRAFT_TAG not in db.get(Disease, topic).aliases


def test_long_draft_fits_editor_form(monkeypatch):
    """AI viết dài hơn ô nhập của trang biên tập thì được cắt ở cuối câu, admin vẫn lưu được."""
    from app.core.schemas import GuideEdit

    long = {**DRAFT, "doctor": "Đi khám khi da lan rộng nhanh. " * 40, "care": "Giữ da sạch và khô ráo. " * 60}
    monkeypatch.setattr(article_draft, "generate", lambda *a, grounding=False, **k: (
        {"reply": "Ghi chú.", "external_sources": list(SOURCES)} if grounding
        else json.dumps(long, ensure_ascii=False)))
    topic = make_topic()
    assert article_draft.write_draft(topic) is True
    with SessionLocal() as db:
        data = db.get(ArticleGuide, topic).data
    assert data["doctor"].endswith("nhanh.") and data["care"].endswith("ráo.")
    GuideEdit(**{**data, "confused": []})


def test_clip_text_without_sentence_end():
    assert article_draft.clip("ngắn", 10) == "ngắn"
    assert len(article_draft.clip("từ " * 300, 600)) <= 600
