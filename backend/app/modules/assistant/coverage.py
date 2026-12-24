"""Nhận ra câu hỏi về một bệnh mà thư viện chưa có bài.

Truy xuất theo từ khóa và dấu hiệu dễ trả bài lạc đề cho loại câu hỏi này: "sốt xuất huyết" chứa dấu hiệu
"sốt" nên từng ra bài Cúm, "bệnh sởi có lây không" ra bài Chấy. Khi gặp, trợ lý nói rõ thư viện chưa có
(hoặc tra web nếu được phép) thay vì trích một bệnh khác.
"""

import re
import unicodedata

from sqlalchemy import select

from app.data.article_guides import GUIDES
from app.database.models import Disease
from app.modules.assistant.knowledge import ALIASES, NAMES, has_accents, normalize
from app.modules.library.icd.visibility import visible_icd
from app.modules.library.search_index import cached_list

# Bệnh hay được hỏi nhưng tên ICD tiếng Việt viết khác cách gọi thường ngày.
COMMON = """
sốt xuất huyết|sốt rét|sốt phát ban|sốt siêu vi|sốt virus|sốt mò|sởi|rubella|quai bị|ho gà|bạch hầu|uốn ván|bại liệt|
bệnh dại|bệnh lao|lao phổi|viêm phổi|viêm gan|xơ gan|gan nhiễm mỡ|viêm màng não|viêm não|nhiễm trùng máu|hiv|aids|covid|
giang mai|bệnh lậu|chlamydia|đậu mùa khỉ|đậu mùa|bệnh phong|tai biến mạch máu não|đột quỵ|nhồi máu cơ tim|suy tim|
giãn tĩnh mạch|suy giãn tĩnh mạch|trầm cảm|rối loạn lo âu|tự kỷ|tâm thần phân liệt|mất ngủ|rối loạn tiền đình|alzheimer|
thoát vị đĩa đệm|thoái hóa cột sống|gai cột sống|viêm ruột thừa|viêm đại tràng|viêm tụy|trĩ|thiếu máu|máu nhiễm mỡ|
mỡ máu|bướu cổ|basedow|buồng trứng đa nang|u xơ tử cung|lạc nội mạc tử cung|viêm phụ khoa|viêm âm đạo|liệt dương|
tuyến tiền liệt|cận thị|đau mắt đỏ|đục thủy tinh thể|tăng nhãn áp|down|tay chân run|ung thư máu|bạch cầu cấp
""".replace("\n", "").split("|")
# "Ung thư phổi", "ung thư vú"…: thư viện chỉ có ung thư da và bệnh của da.
OTHER_CANCER = {True: re.compile(r"\bung thư (?!da\b|tế bào|hắc tố|biểu mô|có\b|là\b|không\b)\w+"),
                False: re.compile(r"\bung thu (?!da\b|te bao|hac to|bieu mo|co\b|la\b|khong\b)\w+")}


def _words(text):
    return tuple(re.findall(r"\w+", unicodedata.normalize("NFC", text).lower()))


def library_names(db):
    """Mọi cách gọi của các bài đang xuất bản, dạng dãy từ có dấu."""
    names = set()
    for name, english in db.execute(select(Disease.name, Disease.english_name).where(Disease.published == True)):  # noqa: E712
        for value in [name, english, *(GUIDES.get(english) or {}).get("aka", [])]:
            names.update([_words(value), _words(value.split("(")[0])])
            names.update(_words(inner) for inner in re.findall(r"\(([^)]*)\)", value))
    names.discard(())
    return names


def _build(db):
    names = library_names(db)
    signs = {_words(term) for terms in ALIASES.values() for term in terms}
    signs |= {_words(part) for name in NAMES.values() for part in name.split("/")}
    common = {_words(name) for name in COMMON}
    phrases = set(common)
    for title, aliases in db.execute(select(Disease.name, Disease.aliases).where(
            Disease.review_status == "icd_classification", visible_icd())):
        words = _words(title)
        # Chương 21 là triệu chứng ("đau bụng", "ho"), không phải tên bệnh.
        if 2 <= len(words) <= 5 and "chapter:21" not in (aliases or []):
            phrases.add(words)
    # Tên là phần đầu của một bài đang có ("chàm" của "Chàm đồng tiền") thì thư viện trả lời được.
    phrases = {p for p in phrases if p not in signs and not any(n[:len(p)] == p for n in names)}

    def joined(values, fold):
        return {" ".join(normalize(w) if fold else w for w in value) for value in values}

    return {
        "names": {True: joined(names, False), False: joined(names, True)},
        # Gõ không dấu dễ trùng từ thường ("đau có" ~ "đau cơ"): tên ICD phải từ ba từ, tên một từ thì bỏ.
        "missing": {True: joined(phrases, False),
                    False: joined((p for p in phrases if len(p) > 2 or (p in common and (len(p) > 1 or p[0].isascii()))), True)},
    }


def missing_disease(question, db):
    """Tên bệnh được hỏi mà thư viện chưa có bài, hoặc None."""
    known = cached_list(db, "assistant-coverage", _build)
    accented = has_accents(question)
    words = _words(question) if accented else _words(normalize(question))
    spans = {" ".join(words[i:j]) for i in range(len(words)) for j in range(i + 1, min(i + 7, len(words)) + 1)}
    if spans & known["names"][accented]:
        return None  # câu hỏi có nêu một bệnh trong thư viện
    found = spans & known["missing"][accented]
    if found:
        return max(found, key=len)
    cancer = OTHER_CANCER[accented].search(" ".join(words))
    return cancer.group() if cancer else None
