"""Trợ lý: nhận diện ý định câu hỏi và cảnh báo dấu hiệu cần đi khám ngay."""

import pytest

from app.modules.assistant.intents import detect_intent, red_flags, urgent_notice


@pytest.mark.parametrize("question, flag", [
    ("bị nổi mề đay rồi khó thở", "khó thở"),
    ("kho tho va noi man do", "khó thở"),  # gõ không dấu
    ("sưng môi sau khi ăn tôm", "sưng môi, mặt hoặc họng"),
    ("đau ngực trái lan ra tay", "đau ngực"),
    ("tôi không thở được", "khó thở"),
    ("mệt k thở nổi", "khó thở"),
    ("khong tho duoc", "khó thở"),
    ("thở không ra hơi", "khó thở"),
    ("đau ở vùng ngực", "đau ngực"),
    ("ngực đau quá", "đau ngực"),
    ("mặt sưng phù", "sưng môi, mặt hoặc họng"),
    ("môi bị sưng to", "sưng môi, mặt hoặc họng"),
    ("nôn máu", "chảy máu nhiều"),
    ("máu chảy không ngừng", "chảy máu nhiều"),
    # "không", "chưa", "hết" thuộc ý khác, không phủ định dấu hiệu nguy hiểm.
    ("uống thuốc không đỡ, khó thở", "khó thở"),
    ("uống thuốc không đỡ khó thở", "khó thở"),
    ("uong thuoc khong do, kho tho", "khó thở"),
    ("mấy hôm chưa khỏi, đau ngực", "đau ngực"),
    ("chưa hết khó thở", "khó thở"),
    ("hết sốt, co giật", "lơ mơ, ngất hoặc co giật"),
    ("không sốt nhưng khó thở", "khó thở"),
    ("mụn nước gần mắt", "zona hoặc mụn nước gần mắt"),
    ("tôi muốn chết", "ý nghĩ tự làm hại bản thân"),
    ("toi muon tu tu", "ý nghĩ tự làm hại bản thân"),
])
def test_red_flags_detected(question, flag):
    assert flag in red_flags(question)


@pytest.mark.parametrize("question", [
    "nổi mẩn ngứa nhưng không khó thở",
    "mụn trứng cá ở lưng",
    "vảy nến có lây không",
    "tôi không bị khó thở",
    "không còn khó thở",
    "đã hết khó thở",
    "khong kho tho",
    "không có dấu hiệu khó thở",
    "chưa từng ngất",
    "ngứa muốn chết",
    "ngua muon chet",
    "bệnh lan từ từ",
    "benh lan tu tu",
    "mụn nước ở mắt cá chân",
    "kem bôi mặt phù hợp",
])
def test_no_red_flag(question):
    assert red_flags(question) == []


def test_urgent_notice_shapes():
    assert urgent_notice([]) is None
    notice = urgent_notice(["khó thở"])
    assert notice["self_harm"] is False and "115" in notice["message"]


@pytest.mark.parametrize("question, intent", [
    ("vảy nến có lây không", "contagion"),
    ("khi nào cần đi khám vì mụn", "doctor"),
    ("nguyên nhân gây chàm", "cause"),
])
def test_detect_intent(question, intent):
    assert detect_intent(question) == intent


def test_chat_returns_urgent_notice(client):
    data = client.post("/api/v1/chat", json={"question": "nổi mề đay và khó thở"}).json()
    assert data["urgent"]["title"] == "Cần đi khám ngay"
    assert "khó thở" in data["urgent"]["flags"]


def test_chat_without_red_flag_has_no_notice(client):
    data = client.post("/api/v1/chat", json={"question": "vảy nến có lây không"}).json()
    assert "urgent" not in data
