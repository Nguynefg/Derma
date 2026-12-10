"""Phần hướng dẫn của bài: mặc định trong app/data/article_guides*.py, biên tập viên sửa được.

Bản đã sửa lưu ở bảng tblarticle_guides và được áp lên GUIDES (dict dùng chung cho trang bài,
tìm kiếm, trợ lý, kết quả ảnh) khi khởi động và ngay sau mỗi lần lưu, nên mọi nơi đọc GUIDES
thấy nội dung mới mà không cần sửa từng nơi.
"""

from copy import deepcopy

from sqlalchemy import select

from app.data.article_guides import GUIDES, SITES
from app.modules.assistant.intents import CONTAGIOUS, NOT_CONTAGIOUS

DEFAULTS = deepcopy(GUIDES)
DEFAULT_CONTAGIOUS = dict(CONTAGIOUS)
DEFAULT_NOT_CONTAGIOUS = set(NOT_CONTAGIOUS)
EMPTY = {"aka": [], "sites": [], "doctor": "", "confused": [], "care": ""}
NOT_CONTAGIOUS_TEXT = "Không lây từ người sang người."


def contagion_text(english_name):
    if english_name in CONTAGIOUS:
        return CONTAGIOUS[english_name]
    return NOT_CONTAGIOUS_TEXT if english_name in NOT_CONTAGIOUS else ""


def apply_override(english_name, data):
    """Áp bản đã sửa của một bài lên dữ liệu dùng chung (data rỗng/None: trở về mặc định)."""
    base = deepcopy(DEFAULTS.get(english_name, EMPTY))
    if data:
        base.update({key: value for key, value in data.items() if key in EMPTY})
        base["confused"] = [tuple(pair) for pair in base["confused"]]
    if base == EMPTY and english_name not in DEFAULTS:
        GUIDES.pop(english_name, None)
    else:
        GUIDES[english_name] = base
    contagion = (data or {}).get("contagion")
    CONTAGIOUS.pop(english_name, None)
    NOT_CONTAGIOUS.discard(english_name)
    if contagion is None:
        if english_name in DEFAULT_CONTAGIOUS:
            CONTAGIOUS[english_name] = DEFAULT_CONTAGIOUS[english_name]
        elif english_name in DEFAULT_NOT_CONTAGIOUS:
            NOT_CONTAGIOUS.add(english_name)
    elif contagion.strip() == NOT_CONTAGIOUS_TEXT:
        NOT_CONTAGIOUS.add(english_name)
    elif contagion.strip():
        CONTAGIOUS[english_name] = contagion.strip()


def load_overrides(db):
    """Nạp mọi bản đã sửa khi khởi động; trả về số bài có bản sửa."""
    from app.database.models import ArticleGuide, Disease

    rows = db.execute(
        select(Disease.english_name, ArticleGuide.data).join(
            ArticleGuide, ArticleGuide.disease_id == Disease.id
        )
    ).all()
    for english_name, data in rows:
        apply_override(english_name, data)
    return len(rows)


def validate(guide, db):
    """Kiểm tra dữ liệu từ form: vị trí hợp lệ, bệnh "dễ nhầm" phải là bài đang có."""
    from app.database.models import Disease

    unknown_sites = set(guide["sites"]) - set(SITES)
    if unknown_sites:
        raise ValueError("Vị trí không hợp lệ: " + ", ".join(sorted(unknown_sites)))
    names = [item["english_name"] for item in guide["confused"]]
    if names:
        existing = set(db.scalars(select(Disease.english_name).where(
            Disease.english_name.in_(names), Disease.review_status != "icd_classification"
        )))
        missing = [name for name in names if name not in existing]
        if missing:
            raise ValueError("Bệnh dễ nhầm không có trong thư viện: " + ", ".join(missing))
    return {
        "aka": [a.strip() for a in guide["aka"] if a.strip()],
        "sites": guide["sites"],
        "doctor": guide["doctor"].strip(),
        "confused": [[item["english_name"], item["hint"].strip()] for item in guide["confused"]],
        "care": guide["care"].strip(),
        "contagion": guide["contagion"].strip(),
    }
