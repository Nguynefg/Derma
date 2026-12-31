"""Conservative, reversible article/ICD associations; source rows remain intact."""

from app.modules.library.library_source import source_data, preload_sources

from collections import defaultdict
from sqlalchemy import case, func, select
from sqlalchemy.orm import load_only
from app.database.connection import Disease
from app.modules.library.icd.translation import translated_title
from app.modules.library.icd.urls import official_url


def article_icd_links(db):
    articles = db.scalars(
        select(Disease).options(load_only(Disease.id, Disease.name, Disease.english_name, Disease.aliases)).where(
            Disease.published == True, Disease.review_status != "icd_classification"
        )
    ).all()
    by_name = defaultdict(list)
    for article in articles:
        if article.english_name.strip():
            by_name[article.english_name.strip().lower()].append(article.id)
    if not by_name:
        return {}
    # So tên trong Python: lower(...) IN (hàng trăm tên) trên cả bảng ICD mất ~1,7 s ở SQL Server,
    # còn đọc riêng hai cột tên chỉ mất vài chục ms. Mục nhập kiểu cũ giữ tên gốc đầy đủ trong
    # summary (english_name bị cắt còn 120 ký tự); summary dài hơn tên dài nhất thì không cần đọc.
    truncated = {name[:120].strip() for name in by_name}
    longest = max(map(len, by_name))
    short_summary = case((func.length(Disease.summary) <= longest, Disease.summary), else_="")
    wanted = [
        identity
        for identity, english, summary in db.execute(
            select(Disease.id, Disease.english_name, short_summary).where(
                Disease.review_status == "icd_classification"
            )
        )
        if (english or "").strip().lower() in truncated or (summary or "").strip().lower() in by_name
    ]
    candidates = []
    for offset in range(0, len(wanted), 500):
        candidates.extend(db.scalars(
            select(Disease).options(load_only(Disease.id, Disease.aliases, Disease.details)).where(
                Disease.id.in_(wanted[offset:offset + 500])
            )
        ))
    matches = defaultdict(list)
    retained = [a for a in articles if any(alias.startswith('merged-id:') for alias in (a.aliases or []))]
    preload_sources(db, retained)
    for article in retained:
        data = source_data(article)
        if data.get('class_kind') != 'category' or by_name.get(data.get('title','').strip().lower()) != [article.id]:
            continue
        old_ids = [int(a[10:]) for a in article.aliases if a.startswith('merged-id:') and a[10:].isdigit()]
        if len(old_ids) == 1:
            matches[article.id].append({'id':old_ids[0],'title':article.name,
                'original_title':data['title'],'code':data.get('code'),
                'chapter':data.get('chapter_no',''),'source_url':official_url(data.get('browser_url',''))})
    preload_sources(db, candidates)
    for row in candidates:
        data = source_data(row)
        name = data.get("title", "").strip().lower()
        # Never merge blocks, chapters, approximate names or ambiguous matches.
        if data.get("class_kind") != "category" or len(by_name.get(name, [])) != 1:
            continue
        matches[by_name[name][0]].append(
            {
                "id": row.id,
                "title": translated_title(row, data["title"]),
                "original_title": data["title"],
                "code": data.get("code"),
                "chapter": data.get("chapter_no", ""),
                "source_url": official_url(data.get("browser_url", "")),
            }
        )
    return {article_id: rows[0] for article_id, rows in matches.items() if len(rows) == 1}
