"""Mục ICD không phải một bệnh riêng: ẩn khỏi thư viện công khai, dữ liệu vẫn giữ nguyên trong CSDL.

Bỏ một nhóm khỏi HIDDEN_CHAPTERS (hoặc đặt HIDE_NON_DISEASE = False) rồi khởi động lại máy chủ
là các mục hiện lại: sync_hidden_markers gỡ nhãn khỏi mục không còn khớp quy tắc.
"""
import json
import re

from sqlalchemy import Text, cast, or_, select, update

from app.database.models import Disease, DocumentVersion, MedicalDocument
from app.modules.library.library_source import SOURCE_PREFIX

HIDE_NON_DISEASE = True
MARKER = "hidden:non-disease"
PARENT_PREFIX = "icd-parent:"  # nhãn trên thể con, ví dụ "icd-parent:6C40"
# 22: chấn thương, ngộ độc; 26: y học cổ truyền (thể/chứng, không phải bệnh theo y học hiện đại).
HIDDEN_CHAPTERS = {"22", "26"}
# Mã "khác" (…Y) và "không đặc hiệu" (…Z): ô chứa để ghi mã, nội dung trùng với mục cha.
RESIDUAL_CODE = re.compile(r"[YZ]$")
# Tên gốc (tiếng Anh, WHO) của những mục không phải một bệnh cụ thể:
NON_DISEASE_TITLE = re.compile(
    "|".join([
        r"^(maternal|pregnancy) care\b",  # lượt chăm sóc, theo dõi thai sản
        r"^(other|certain specified)\b|\bother specified\b|\bunspecified\b",  # ô chứa còn sót
        r"^(single|multiple) (spontaneous )?delivery\b|^delivery\b",  # cách sinh
        r"^(fetus|newborn)( (and|or) newborn)? affected by\b",  # bối cảnh ảnh hưởng thai/sơ sinh
        r"-TEST$",  # bản ghi thử còn sót trong dữ liệu WHO
    ]),
    re.I,
)
# JA66: phát hiện khi sàng lọc trước sinh; HA40: yếu tố căn nguyên; RA00: nhóm dùng khẩn cấp;
# LD47.0/.1: người mang chuyển đoạn/đảo đoạn cân bằng nhưng bình thường; KD37: phơi nhiễm khói thuốc;
# HA6x: không phù hợp giới, WHO không còn xếp là bệnh hay rối loạn tâm thần.
NON_DISEASE_CODE = re.compile(r"^(JA66|HA40|HA6)|^(RA00|LD47\.[01]|KD37)$")


def is_hidden(data):
    if not HIDE_NON_DISEASE or data.get("class_kind") == "chapter":
        return False
    code = (data.get("code") or "").strip().upper()
    return (
        str(data.get("chapter_no") or "") in HIDDEN_CHAPTERS
        or not code  # mục mồ côi không mã, trùng với mục có mã
        or bool(RESIDUAL_CODE.search(code) or NON_DISEASE_CODE.search(code))
        or bool(NON_DISEASE_TITLE.search((data.get("title") or "").strip()))
    )



def parent_code(code):
    """Mã cha trực tiếp: 6C40.21 → 6C40.2, 6C40.2 → 6C40; mã không có dấu chấm thì không có cha."""
    base, dot, suffix = code.partition(".")
    if not dot or not suffix:
        return None
    return base if len(suffix) == 1 else base + "." + suffix[:-1]


def read_sources(db):
    """Dữ liệu gốc WHO của mọi mục ICD: {id: source}, từ cột details hoặc tài liệu nguồn."""
    sources, need_source = {}, []
    for identity, details in db.execute(
        select(Disease.id, Disease.details).where(Disease.review_status == "icd_classification")
    ):
        try:
            data = json.loads(details)
        except (TypeError, ValueError):
            data = None
        if isinstance(data, dict) and "class_kind" in data:
            sources[identity] = data
        else:
            need_source.append(identity)
    for offset in range(0, len(need_source), 500):
        for identity, content in db.execute(
            select(MedicalDocument.disease_id, DocumentVersion.content)
            .join(DocumentVersion, DocumentVersion.document_id == MedicalDocument.id)
            .where(
                MedicalDocument.disease_id.in_(need_source[offset : offset + 500]),
                MedicalDocument.slug.startswith(SOURCE_PREFIX),
                DocumentVersion.version == MedicalDocument.version,
            )
        ):
            sources[identity] = json.loads(content)["source"]
    return sources


def build_markers(db):
    """Nhãn mong muốn cho từng mục: ẩn, hoặc là thể con của một mục cha đang hiện."""
    sources = read_sources(db)
    hidden = {i for i, data in sources.items() if is_hidden(data)}
    visible_codes = {
        (data.get("code") or "").strip().upper(): i
        for i, data in sources.items()
        if i not in hidden and data.get("code")
    }
    wanted = {}
    for identity, data in sources.items():
        if identity in hidden:
            wanted[identity] = {MARKER}
            continue
        parent = parent_code((data.get("code") or "").strip().upper())
        # Thể con chỉ gộp vào mục cha khi mục cha có thật và đang hiện; nếu không thì tự đứng.
        wanted[identity] = {PARENT_PREFIX + parent} if parent in visible_codes else set()
    return wanted


def sync_hidden_markers(engine):
    """Gắn/gỡ nhãn ẩn và nhãn thể con theo quy tắc hiện tại. Chạy lúc khởi động.

    Lọc bằng nhãn trong aliases (một phép LIKE) thay vì NOT IN hàng nghìn id: trên SQL Server,
    NOT IN qua OPENJSON với ~7.000 id mất hơn hai phút cho một truy vấn.
    """
    from sqlalchemy.orm import Session

    with Session(engine) as db, db.begin():
        wanted = build_markers(db)
        changes = {}
        for identity, aliases in db.execute(
            select(Disease.id, Disease.aliases).where(Disease.review_status == "icd_classification")
        ):
            aliases = list(aliases or [])
            current = {a for a in aliases if a == MARKER or a.startswith(PARENT_PREFIX)}
            target = wanted.get(identity, set())
            if current != target:
                kept = [a for a in aliases if a not in current]
                changes[identity] = [*kept, *sorted(target)]
        if changes:
            db.execute(
                update(Disease),
                [{"id": identity, "aliases": aliases} for identity, aliases in changes.items()],
            )
    hidden = sum(MARKER in w for w in wanted.values())
    subtypes = sum(any(a.startswith(PARENT_PREFIX) for a in w) for w in wanted.values())
    return {"hidden": hidden, "subtypes": subtypes, "changed": len(changes)}


def is_marked(row):
    return MARKER in (row.aliases or [])


def _aliases_contain(text):
    return cast(Disease.aliases, Text).contains(text, autoescape=True)


def visible_icd():
    """Điều kiện SQL loại các mục mang nhãn ẩn."""
    return or_(Disease.aliases.is_(None), ~_aliases_contain('"' + MARKER + '"'))


def top_level_icd():
    """Điều kiện SQL loại các thể con (dùng khi duyệt; tìm kiếm vẫn ra thể con)."""
    return or_(Disease.aliases.is_(None), ~_aliases_contain('"' + PARENT_PREFIX))


def children_of(code):
    """Điều kiện SQL chọn các thể con trực tiếp của một mã."""
    return _aliases_contain('"' + PARENT_PREFIX + (code or "").strip().upper() + '"')
