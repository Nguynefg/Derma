"""Trợ lý hỏi đáp: BM25 nội bộ, câu hỏi nối tiếp, nhận diện triệu chứng."""

import pytest


@pytest.mark.parametrize("question", ["ho", "a", "🙂"])
def test_chat_accepts_very_short_question(client, question):
    response = client.post("/api/v1/chat", json={"question": question})
    assert response.status_code == 200, response.text
    assert response.json()["reply"]


@pytest.mark.parametrize("question", [
    "Viêm da cơ địa là gì?",
    "Triệu chứng của mụn trứng cá",
    "bệnh vảy nến điều trị thế nào",
])
def test_chat_finds_library_passages(client, question):
    data = client.post("/api/v1/chat", json={"question": question}).json()
    assert data["status"] == "supported", question
    assert data["passages"]


@pytest.mark.parametrize("question, expected", [
    ("chàm là gì", "eczema|atopic dermatitis"),
    ("eczema là gì", "eczema|atopic dermatitis"),
    ("zona", "Shingles"),
    ("Cúm là gì?", "Flu"),
    ("Mề đay", "Hives"),
    ("nấm da", "tinea"),
])
def test_chat_short_common_term(client, question, expected):
    """Câu hỏi chỉ có tên bệnh (một hoặc hai từ) vẫn tìm được bài."""
    data = client.post("/api/v1/chat", json={"question": question}).json()
    assert data["status"] == "supported", question
    title = data["passages"][0]["title"].lower()
    assert any(name.lower() in title for name in expected.split("|")), title


def test_accents_distinguish_topics(client):
    """'nấm da' (nhiễm nấm) khác 'nám da' (melasma)."""
    fungal = client.post("/api/v1/chat", json={"question": "nấm da"}).json()
    melasma = client.post("/api/v1/chat", json={"question": "nám da"}).json()
    assert all("melasma" not in p["title"].lower() for p in fungal["passages"])
    assert "melasma" in melasma["passages"][0]["title"].lower()


def test_chat_greeting_is_not_searched(client):
    data = client.post("/api/v1/chat", json={"question": "Xin chào"}).json()
    assert data["status"] == "general"
    assert data["passages"] == []


def test_chat_followup_uses_previous_topic(client):
    history = [{"role": "user", "content": "Vảy nến là gì?"},
               {"role": "assistant", "content": "Vảy nến là bệnh da mạn tính."}]
    data = client.post("/api/v1/chat", json={"question": "Bệnh đó phòng ngừa thế nào?",
                                             "history": history}).json()
    assert data["status"] == "supported"


@pytest.mark.parametrize("question", [
    "Còn cách chăm sóc thì sao?",
    "Thế còn điều trị?",
    "Khi nào cần đi khám?",
])
def test_chat_common_followups_keep_topic(client, question):
    history = [{"role": "user", "content": "Vảy nến có lây không?"},
               {"role": "assistant", "content": "Vảy nến không lây từ người sang người."}]
    data = client.post("/api/v1/chat", json={"question": question, "history": history}).json()
    assert data["status"] == "supported", question
    assert any("psoriasis" in (p.get("title") or "").lower() for p in data["passages"]), question


@pytest.mark.parametrize("question", [
    "Bệnh zzz hiếm gặp là gì",
    "đau răng khôn phải làm sao",
    "cách nấu phở bò",
    "giá vàng hôm nay",
])
def test_chat_no_unrelated_passages(client, question):
    data = client.post("/api/v1/chat", json={"question": question}).json()
    assert data["status"] == "insufficient_evidence"


def test_chat_external_unavailable_without_key(client):
    data = client.post("/api/v1/chat", json={"question": "cách nấu phở bò",
                                             "allow_external_ai": True}).json()
    assert data["status"] == "insufficient_evidence"
    assert data.get("fallback", {}).get("status") == "unavailable"


def test_chat_validation(client):
    assert client.post("/api/v1/chat", json={"question": "   "}).status_code == 422
    assert client.post("/api/v1/chat", json={"question": "x" * 4001}).status_code == 422


def test_answers_endpoint(client):
    data = client.post("/api/v1/answers", json={"question": "Viêm da cơ địa là gì?"}).json()
    assert data["status"] == "supported"
    assert all(p.get("source") or p.get("title") or p.get("disease_id") for p in data["passages"])


def test_parse_symptoms(client):
    data = client.post("/api/v1/nlp/parse", json={"question": "ngứa và nổi mẩn đỏ"}).json()
    assert any(s["name"] == "Ngứa" for s in data["symptoms"])


def test_chat_rate_limit(client):
    codes = [client.post("/api/v1/chat", json={"question": "Xin chào"}).status_code
             for _ in range(11)]
    assert codes[-1] == 429


def test_contagion_answer_opens_matching_section(client):
    data = client.post("/api/v1/chat", json={"question": "Vảy nến có lây không?"}).json()
    assert data["answer"]["section"] == "contagion" and data["answer"]["label"] == "Có lây không"
    article = client.get(f"/api/v1/diseases/{data['answer']['slug']}").json()
    assert article["guide"]["contagion"] in data["reply"]


@pytest.mark.parametrize("question", [
    "Bệnh sốt xuất huyết lây qua đường nào?",  # từng trả bài Cúm vì trùng dấu hiệu "sốt"
    "bệnh sởi có lây không",  # từng trả bài Chấy đầu
    "ung thư phổi có chữa được không",  # từng trả bài Bỏng nắng
    "sot xuat huyet lay qua duong nao",
])
def test_uncovered_disease_gets_no_other_article(client, question):
    data = client.post("/api/v1/chat", json={"question": question}).json()
    assert data["status"] == "insufficient_evidence", data
    assert data["passages"] == []
    assert "chưa có bài về bệnh bạn hỏi" in data["reply"]


@pytest.mark.parametrize("question", [
    "vảy nến và sởi khác gì nhau", "bị sốt và ho mấy ngày nay", "ung thư da là gì", "da khô nên làm gì", "chàm là gì",
])
def test_covered_topics_still_answered(client, question):
    assert client.post("/api/v1/chat", json={"question": question}).json()["passages"], question


def test_library_names_are_never_blocked(client):
    from app.database.connection import SessionLocal
    from app.modules.assistant.coverage import missing_disease

    with SessionLocal() as db:
        for item in client.get("/api/v1/diseases").json()["items"]:
            for name in [item["name"], *(item["guide"] or {}).get("aka", [])]:
                assert missing_disease(f"{name} có lây không", db) is None, name
