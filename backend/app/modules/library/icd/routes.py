"""Paginated public classification lookup, without publishing draft clinical articles."""

from app.modules.library.library_source import source_data, source_filter, preload_sources

from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.database.connection import get_db, Disease, MedicalDocument, DocumentVersion
from app.modules.library.icd.chapters import CHAPTER_TITLES_VI
from app.modules.library.icd.terminology import medical_title
from app.modules.library.icd.translation import packaged_title, translated_title
from app.modules.library.icd.urls import official_url
from app.modules.library.library_groups import specific_group, group_title
from app.modules.library.library_editorial import editorials
from app.modules.library.library_order import alphabetical
from app.modules.library.library_pagination import article_page
from app.modules.library.icd.visibility import (
    HIDDEN_CHAPTERS, HIDE_NON_DISEASE, PARENT_PREFIX, is_marked, top_level_icd, visible_icd,
)

router = APIRouter(prefix="/api/v1/icd", tags=["Thư viện sức khỏe"])
KINDS = {"chapter": "Nhóm chủ đề", "block": "Nhóm chủ đề", "category": "Nội dung thư viện"}


def group_name(chapter):
    return {
        "25": "Thông tin sức khỏe đặc biệt",
        "26": "Y học cổ truyền",
        "V": "Đánh giá chức năng",
        "X": "Giải phẫu, hoạt chất và thông tin bổ sung",
    }.get(chapter, CHAPTER_TITLES_VI.get(chapter, "Kiến thức sức khỏe"))


def base_query():
    """Mục ICD công khai: bỏ các mục không phải bệnh riêng (xem icd/visibility.py)."""
    return select(Disease).where(Disease.review_status == "icd_classification", visible_icd())


def item(row, edit=None):
    data = source_data(row)
    result = {
        "id": row.id,
        "title": (
            CHAPTER_TITLES_VI.get(data["chapter_no"], data["title"])
            if data["class_kind"] == "chapter"
            else translated_title(row, data["title"])
        ),
        "original_title": data["title"],
        "chapter_title": group_name(data["chapter_no"]),
        "group_name": specific_group(data) or group_name(data["chapter_no"]),
        "code": data.get("code"),
        "kind": data["class_kind"],
        "kind_name": KINDS.get(data["class_kind"], data["class_kind"]),
        "chapter": data["chapter_no"],
        "uri": data["linearization_uri"],
        "parent_uri": data.get("parent_uri"),
        "source_url": official_url(data["browser_url"]),
    }
    if 'article-columns:v1' in (row.aliases or []) or any(a.startswith('merged-id:') for a in (row.aliases or [])):
        result.update(title=medical_title(data['title'], next((a[3:] for a in row.aliases if a.startswith('vi:')), row.name)),
            group_name=specific_group(data) or group_title(row.category),
            article_content={key: getattr(row, key) for key in ['summary', 'details', 'risk_factors', 'prevention']})
    if edit and not edit["published"]:
        # Bản nháp của biên tập viên nằm ngay trong các cột của mục: không đưa ra trang công khai.
        result.pop("article_content", None)
        result["title"] = medical_title(data["title"], packaged_title(data["title"]))
        result["group_name"] = specific_group(data) or group_name(data["chapter_no"])
    if edit and edit["published"]:
        result.update(
            title=edit["name"],
            group_name=edit["category"],
            article_content={
                key: edit[key] for key in ["summary", "details", "risk_factors", "prevention"]
            },
            editorial_source={"title": edit["source_title"], "url": edit["source_url"]},
        )
    return result


@router.get("/summary")
def summary(db: Session = Depends(get_db)):
    """Trang Thư viện gọi mỗi lần mở; dựng mất vài giây trên SQL Server nên dùng bản nhớ sẵn."""
    from app.modules.library.search_index import cached_list

    return cached_list(db, "icd-summary", build_summary)


def build_summary(db):
    from app.modules.library.search_index import cached_icd_links

    total = db.scalar(select(func.count()).select_from(base_query().subquery()))
    chapters = []
    rows = db.scalars(
        base_query().where(source_filter("class_kind", "chapter"))
    ).all()
    for row in rows:
        value = item(row)
        chapters.append({"code": value["chapter"], "title": value["group_name"]})
    # Chapter headings can be intentionally removed while their disease entries
    # remain. Derive available filters from the retained source markers instead.
    if not chapters:
        available = set()
        for aliases in db.scalars(select(Disease.aliases).where(Disease.review_status == 'icd_classification')):
            available.update(a[8:] for a in (aliases or []) if isinstance(a,str) and a.startswith('chapter:'))
        chapters = [{'code': code, 'title': group_name(code)} for code in sorted(available)]
    hidden_chapters = HIDDEN_CHAPTERS if HIDE_NON_DISEASE else set()
    chapters = sorted(
        {c["code"]: c for c in chapters if c["code"] not in hidden_chapters}.values(),
        key=lambda c: c["code"],
    )
    return {
        "total": total,
        "merged_articles": len(cached_icd_links(db)),
        "chapters": chapters,
        "language": "en",
        "chapter_language": "vi",
        "notice": "Thư viện sức khỏe gồm bệnh lý, triệu chứng, giải phẫu và các thông tin bổ sung. Nội dung dùng để tham khảo.",
    }


@router.get("")
def search(
    q: str = Query("", max_length=200),
    chapter: str = Query("", max_length=10),
    kind: Literal["", "chapter", "block", "category"] = "",
    page: int = Query(1, ge=1),
    page_size: int = Query(25, ge=1, le=100),
    db: Session = Depends(get_db),
):
    query = base_query()
    if q.strip():
        from app.modules.library.search_index import snapshot, matching_ids, source_code_ids
        index = snapshot(db)
        query = query.where(matching_ids(db, index.search(q) | source_code_ids(db, q, index.links)))
    else:
        query = query.where(top_level_icd())
    if chapter:
        query = query.where(source_filter("chapter_no", chapter))
    if kind:
        query = query.where(
            source_filter("class_kind", kind)
        )
    total = db.scalar(select(func.count()).select_from(query.subquery()))
    rows = article_page(db, query, [*alphabetical(db, Disease.name), Disease.id], page, page_size)
    preload_sources(db, rows)
    edits = editorials(db, [row.id for row in rows])
    return {
        "items": [item(row, edits.get(row.id)) for row in rows],
        "total": total,
        "page": page,
        "page_size": page_size,
    }


@router.get("/{entity_id}")
def detail(entity_id: int, db: Session = Depends(get_db)):
    from app.modules.library.identifiers import find_record
    row = find_record(db, Disease, entity_id)
    merged_public = row is not None and row.published and any(a.startswith('merged-id:') for a in (row.aliases or []))
    if not row or (row.review_status != "icd_classification" and not merged_public):
        raise HTTPException(404, "Không tìm thấy nội dung thư viện.")
    if row.review_status == "icd_classification" and is_marked(row):
        raise HTTPException(404, "Không tìm thấy nội dung thư viện.")
    result = item(row, editorials(db, [row.id]).get(row.id))
    result["metadata"] = source_data(row)
    result["subtypes"] = subtypes(db, row) if row.review_status == "icd_classification" else []
    parent = next((a[len(PARENT_PREFIX):] for a in (row.aliases or []) if a.startswith(PARENT_PREFIX)), None)
    result["parent"] = parent_entry(db, parent) if parent else None
    # Mục đã gộp với một bài biên soạn: trang này là phần tra cứu WHO của chính bài đó.
    result["article"] = (
        full_article(db, row)
        if row.review_status == "icd_classification"
        else {"slug": row.slug, "name": row.name, "relation": "same"}
    )
    result["chapters"] = []
    docs = db.execute(
        select(MedicalDocument.id, MedicalDocument.title, DocumentVersion.content)
        .join(DocumentVersion, DocumentVersion.document_id == MedicalDocument.id)
        .where(
            MedicalDocument.slug.startswith(row.slug.rsplit("-", 1)[0] + "-chapter-"),
            MedicalDocument.slug.endswith("-" + result["chapter"]),
            DocumentVersion.version == 1,
        )
    ).all()
    result["chapters"] = [{"id": d.id, "title": d.title, "content": d.content} for d in docs]
    return result


def full_article(db, row):
    """Bài biên soạn ứng với mục ICD này (cùng mã), hoặc với mã cha gần nhất của nó."""
    from app.modules.library.icd.visibility import parent_code
    from app.modules.library.search_index import cached_icd_links

    links = cached_icd_links(db)
    by_code = {link["code"].upper(): aid for aid, link in links.items() if link.get("code")}
    by_id = {link["id"]: aid for aid, link in links.items()}
    article_id, relation = by_id.get(row.id), "same"
    code = (source_data(row).get("code") or "").upper()
    if article_id is None and code in by_code:
        article_id = by_code[code]
    while article_id is None and code:
        code = (parent_code(code) or "").upper()
        if code in by_code:
            article_id, relation = by_code[code], "parent"
    if article_id is None:
        return None
    article = db.get(Disease, article_id)
    if not article or not article.published:
        return None
    return {"slug": article.slug, "name": article.name, "relation": relation}


def subtypes(db, row):
    """Các thể con trực tiếp, hiện trong trang bệnh gốc thay vì trong danh sách thư viện."""
    from app.modules.library.search_index import child_ids

    ids = child_ids(db, source_data(row).get("code"))
    if not ids:
        return []
    rows = db.scalars(base_query().where(Disease.id.in_(ids))).all()
    preload_sources(db, rows)
    edits = editorials(db, [r.id for r in rows])
    values = [item(r, edits.get(r.id)) for r in rows]
    return sorted(
        ({"id": v["id"], "code": v["code"], "title": v["title"]} for v in values),
        key=lambda v: v["code"] or "",
    )


def parent_entry(db, code):
    """Bệnh gốc trực tiếp của một thể con, để trang thể con dẫn ngược lên."""
    from app.modules.library.search_index import source_code_ids

    ids = source_code_ids(db, code, {})
    row = db.scalar(base_query().where(Disease.id.in_(ids))) if ids else None
    if not row:
        return None
    value = item(row, editorials(db, [row.id]).get(row.id))
    return {"id": value["id"], "code": value["code"], "title": value["title"]}
