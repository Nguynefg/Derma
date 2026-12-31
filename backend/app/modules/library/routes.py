"""Library HTTP endpoints."""

from app.modules.library.library_source import source_filter, preload_sources

import re
import unicodedata
from fastapi import APIRouter, Depends, HTTPException, Query, Request
from typing import Literal
from app.modules.library.identifiers import find_record
from sqlalchemy import select, func, or_, and_, false, case
from app.data.article_guides import GUIDES
from app.database.models import MedicalDocument
from sqlalchemy.orm import Session
from app.database.connection import get_db, Disease, Symptom, DiseaseSymptom
from app.modules.library.catalog import normalize, serialize_disease, preload_disease_relations
from app.modules.library.specialties import specialty_for, DERMATOLOGY_CATEGORIES, GENERAL_SPECIALTIES
from app.modules.library.icd.routes import item as icd_item
from app.modules.library.icd.visibility import top_level_icd, visible_icd
from app.modules.library.library_editorial import editorials, PREFIX
from app.modules.library.library_order import alphabetical
from app.modules.library.library_pagination import article_page
from app.modules.library.search_index import (
    cached_icd_links, cached_json, cached_list, encoded, matching_ids, snapshot, source_code_ids,
)

router = APIRouter()


def first_letter(name):
    """Chữ cái mục lục: bỏ dấu (Á → A, Ư → U) nhưng giữ Đ riêng như bảng chữ cái tiếng Việt."""
    head = unicodedata.normalize("NFD", (name or "?").strip()[:1].upper())[:1]
    return head if head.isalpha() else "#"


def article_names(db):
    return cached_list(db, "article-names", lambda session: session.execute(select(Disease.id, Disease.name).where(
        Disease.published == True, Disease.review_status != "icd_classification"
    )).all())

ICD_SPECIALTIES = {
    "Da liễu": ["14"],
    "Hô hấp": ["12"],
    "Tiêu hóa": ["13"],
    "Tim mạch": ["11"],
    "Nội tiết": ["05"],
    "Thần kinh": ["08"],
    "Cơ xương khớp": ["15"],
    "Thận & tiết niệu": ["16"],
    "Tai mũi họng": ["10"],
}


@router.get("/api/v1/library/search")
def combined_library(
    request: Request,
    q: str = Query("", max_length=300),
    content_type: Literal["all", "article", "icd"] = "all",
    specialty: str = Query("", max_length=60),
    category: str = Query("", max_length=60),
    symptom: str = Query("", max_length=50),
    chapter: str = Query("", max_length=10),
    site: str = Query("", max_length=20),
    letter: str = Query("", max_length=1),
    sort: Literal["name", "updated"] = "name",
    page: int = Query(1, ge=1),
    page_size: int = Query(12, ge=1, le=100),
    db: Session = Depends(get_db),
):
    filters = {
        "content_type": content_type, "specialty": specialty, "category": category, "symptom": symptom,
        "chapter": chapter, "site": site, "letter": letter, "sort": sort, "page": page,
        "page_size": page_size,
    }
    # Từ khóa người dùng gõ có thể nói về sức khỏe của họ: chỉ giữ sẵn các trang duyệt, không giữ lượt tìm.
    if q.strip():
        return search_library(db, q, **filters)
    return cached_json(
        request, db, browse_key(filters), lambda session: search_library(session, "", **filters)
    )


def browse_key(filters):
    return ("browse", *filters.values())


def warm_up_browse(db):
    """Dựng sẵn trang đầu của thư viện và của từng chuyên khoa (mỗi trang mất 0,2-0,5 s trên SQL Server)."""
    for specialty in ("", *ICD_SPECIALTIES):
        filters = {
            "content_type": "all", "specialty": specialty, "category": "", "symptom": "", "chapter": "",
            "site": "", "letter": "", "sort": "name", "page": 1, "page_size": 12,
        }
        cached_list(
            db,
            browse_key(filters),
            lambda session, filters=filters: encoded(search_library(session, "", **filters)),
        )


def search_library(
    db, q, *, content_type, specialty, category, symptom, chapter, site, letter, sort, page, page_size
):
    is_icd = and_(Disease.review_status == "icd_classification", visible_icd())
    is_article = and_(Disease.published == True, Disease.review_status != "icd_classification")
    # Duyệt không cần chỉ mục từ khóa (dựng mất ~0,4 s sau mỗi lần sửa thư viện), chỉ cần liên kết ICD.
    index = snapshot(db) if q.strip() else None
    links = index.links if index else cached_icd_links(db)
    linked_ids = [value["id"] for value in links.values()]
    query = select(Disease).where(or_(is_icd, is_article))
    if linked_ids:
        query = query.where(~matching_ids(db, linked_ids))
    if content_type == "article":
        query = query.where(is_article)
    if content_type == "icd":
        query = query.where(or_(is_icd, Disease.id.in_(list(links))))
    if q.strip():
        def search_column(column):
            value = func.lower(column)
            return value.collate("Latin1_General_100_CI_AI") if db.bind.dialect.name == "mssql" else value

        code = re.fullmatch(r"BL\s*0*(\d+)", q.strip(), re.I)
        name_match = matching_ids(db, index.search(q))
        if not code:
            name_match = or_(name_match, matching_ids(db, source_code_ids(db, q, links)))
        if code:
            record = find_record(db, Disease, code.group(1))
            target = record.id if record else -1
            # A linked source is hidden in the list; route its code to the visible article.
            target = next((aid for aid, link in links.items() if link['id'] == target), target)
            name_match = Disease.id == target
        query = query.where(name_match)
    else:
        # Khi duyệt chỉ hiện bệnh gốc; thể con nằm trong trang bệnh gốc và vẫn tìm được.
        query = query.where(top_level_icd())
    # Mở thư viện mà chưa tìm hay lọc gì: chỉ hiện bài biên soạn. Mục tra cứu ICD (nội dung
    # ngắn, phần lớn ngoài da liễu) chỉ ra khi người dùng tìm kiếm hoặc chọn bộ lọc.
    articles_only = content_type == "all" and not (
        q.strip() or specialty or category or symptom or chapter or site or letter
    )
    searchable_icd = None
    if articles_only:
        searchable_icd = db.scalar(select(func.count()).select_from(
            query.where(is_icd).with_only_columns(Disease.id).subquery()
        ))
        query = query.where(is_article)
    if specialty:
        article_match = (
            Disease.category.in_(DERMATOLOGY_CATEGORIES)
            if specialty == "Da liễu"
            else Disease.category == specialty
        )
        icd_match = or_(false(), *[source_filter("chapter_no", c) for c in ICD_SPECIALTIES.get(specialty, [])])
        if specialty == "Khác":
            article_match = ~Disease.category.in_(DERMATOLOGY_CATEGORIES | GENERAL_SPECIALTIES)
            icd_match = ~or_(*[source_filter("chapter_no", c) for codes in ICD_SPECIALTIES.values() for c in codes])
        query = query.where(or_(and_(is_article, article_match), and_(is_icd, icd_match)))
    if category:
        query = query.where(
            or_(
                Disease.category == category,
                Disease.id.in_(
                    select(MedicalDocument.disease_id).where(
                        MedicalDocument.slug.startswith(PREFIX),
                        MedicalDocument.published == True,
                        MedicalDocument.usage_note == category,
                    )
                ),
            )
        )
    if chapter:
        query = query.where(
            or_(
                and_(is_icd, source_filter("chapter_no", chapter)),
                Disease.id.in_([aid for aid, link in links.items() if link["chapter"] == chapter]),
            )
        )
    if site:
        # Vị trí trên cơ thể và mục lục chữ cái chỉ áp dụng cho bài biên soạn.
        names = [name for name, guide in GUIDES.items() if site in guide["sites"]]
        query = query.where(is_article, Disease.english_name.in_(names or [""]))
    if letter:
        ids = [aid for aid, name in article_names(db) if first_letter(name) == letter.upper()]
        query = query.where(is_article, Disease.id.in_(ids or [-1]))
    if symptom:
        row = find_record(db, Symptom, symptom)
        if not row:
            raise HTTPException(422, "Triệu chứng không hợp lệ.")
        query = query.where(
            Disease.id.in_(
                select(DiseaseSymptom.disease_id).where(DiseaseSymptom.symptom_id == row.id)
            )
        )
    counts = query.with_only_columns(
        Disease.id.label('id'), Disease.review_status.label('review_status')
    ).subquery()
    total, article_count = db.execute(select(
        func.count(), func.coalesce(func.sum(case(
            (counts.c.review_status != 'icd_classification', 1), else_=0
        )), 0)
    ).select_from(counts)).one()
    ordering = (
        [Disease.updated_at.desc(), Disease.id] if sort == "updated" else [*alphabetical(db, Disease.name), Disease.id]
    )
    if sort == "name":
        # Bài biên soạn (có ảnh, nội dung đầy đủ) đứng trước mục tra cứu ICD.
        ordering = [case((Disease.review_status == "icd_classification", 1), else_=0), *ordering]
    if q.strip() and sort == "name":
        # Exact names first, then prefixes, before ordinary alphabetical results.
        phrase = " ".join(q.lower().split())
        ordering = [case(
            (or_(search_column(Disease.name) == phrase, search_column(Disease.english_name) == phrase), 0),
            (or_(search_column(Disease.name).startswith(phrase, autoescape=True), search_column(Disease.english_name).startswith(phrase, autoescape=True)), 1),
            else_=2,
        ), *ordering]
    rows = article_page(db, query, ordering, page, page_size)
    items = []
    preload_sources(db, rows)
    preload_disease_relations(db, [r for r in rows if r.review_status != 'icd_classification'])
    edits = editorials(db, [row.id for row in rows])
    for row in rows:
        if row.review_status == "icd_classification":
            value = icd_item(row, edits.get(row.id))
            items.append(
                {
                    "id": row.id,
                    "type": "icd",
                    "title": value["title"],
                    "code": value["code"],
                    "category": value["group_name"],
                    "summary": value.get("article_content", {}).get("summary")
                    or "Thông tin tóm tắt đang được bổ sung.",
                    "icd": value,
                }
            )
        else:
            value = serialize_disease(row, db, links)
            items.append(
                {
                    "id": row.id,
                    "type": "article",
                    "title": row.name,
                    "code": links[row.id]["code"] if row.id in links else value["code"],
                    "category": row.category,
                    "summary": row.summary,
                    "article": value,
                }
            )
    return {
        "items": items,
        "total": total,
        "article_count": article_count,
        "icd_count": total - article_count,
        # Có giá trị khi danh sách mặc định chỉ gồm bài viết: số mục tra cứu tìm/lọc được thêm.
        "searchable_icd": searchable_icd,
        "page": page,
        "page_size": page_size,
    }


@router.get("/api/v1/diseases")
def diseases(request: Request, q: str = "", category: str = "", specialty: str = "", db: Session = Depends(get_db)):
    if len(q) > 300:
        raise HTTPException(422, "Từ khóa quá dài.")
    if q or category or specialty:
        return _disease_list(db, q, category, specialty)
    # Danh sách đầy đủ được mọi trang tải lúc mở web (khoảng 320 KB).
    return cached_json(request, db, "diseases", _disease_list)


def _disease_list(db, q="", category="", specialty=""):
    query = select(Disease).where(Disease.published == True)
    if category:
        query = query.where(Disease.category == category)
    rows = db.scalars(query.order_by(*alphabetical(db, Disease.name), Disease.id)).all()
    tokens = re.findall(r"\w+", normalize(q))
    result = []
    links = cached_icd_links(db)
    preload_disease_relations(db, rows)
    for row in rows:
        if category and row.category != category:
            continue
        if specialty and specialty_for(row.category) != specialty:
            continue
        # The initial page has no keyword: do not tokenize every article.
        words = set(re.findall(r"\w+", normalize(" ".join([
            row.name, row.english_name, row.summary, *row.aliases
        ])))) if tokens else set()
        if all(token in words for token in tokens):
            result.append(serialize_disease(row, db, links))
    return {"items": result, "total": len(result), "method": "keyword-v1"}


@router.get("/api/v1/diseases/{disease_id}")
def disease_detail(disease_id: str, db: Session = Depends(get_db)):
    row = find_record(db, Disease, disease_id)
    if not row or not row.published:
        raise HTTPException(404, "Không tìm thấy bài viết.")
    return serialize_disease(row, db)


