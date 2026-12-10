"""Bounded, per-engine keyword snapshots; never cache private user data."""
import json
import re
from bisect import bisect_left
from collections import OrderedDict, defaultdict
from dataclasses import dataclass
from threading import RLock
from time import monotonic

from sqlalchemy import Integer, cast, event, func, select, case
from sqlalchemy.orm import Session

from app.database.models import (
    Disease, DiseaseSymptom, DocumentVersion, MedicalDocument, Reference, Symptom,
)
from app.data.article_guides import GUIDES
from app.modules.library.catalog import normalize
from app.modules.library.icd.links import article_icd_links
from app.modules.library.library_editorial import PREFIX
from app.modules.library.library_source import SOURCE_PREFIX

_cache = OrderedDict()
_lists = {}  # (engine, key) -> (created, value): ready-made public lists such as all articles.
_lock = RLock()
MAX_AGE = 60  # Also bounds staleness of edits made outside this application.


@dataclass
class Snapshot:
    created: float
    words: list
    postings: dict
    links: dict

    def search(self, query):
        tokens = re.findall(r'\w+', normalize(query))
        if not tokens:
            return set()
        result = None
        for index, token in enumerate(tokens):
            matches = set(self.postings.get(token, ()))
            if index == len(tokens) - 1 and len(token) >= 3:
                position = bisect_left(self.words, token)
                while position < len(self.words) and self.words[position].startswith(token):
                    matches.update(self.postings[self.words[position]])
                    position += 1
            result = matches if result is None else result & matches
            if not result:
                break
        # A matching hidden ICD source must lead to its visible article.
        for article_id, link in self.links.items():
            if link['id'] in result:
                result.add(article_id)
        return result


def cached_list(db, key, build):
    """Return a cached public list, rebuilt after MAX_AGE or after any library commit."""
    slot = (db.get_bind(), key)
    with _lock:
        hit = _lists.get(slot)
        if hit and monotonic() - hit[0] < MAX_AGE:
            return hit[1]
    value = build()
    with _lock:
        _lists[slot] = (monotonic(), value)
    return value


def cached_icd_links(db):
    """Liên kết bài viết – ICD cho trang công khai. Dựng lại sau MAX_AGE hoặc khi thư viện thay đổi.

    article_icd_links quét bảng ICD lớn (~0,6 s trên SQL Server), nên không chạy lại cho từng lượt
    mở bài hay tìm kiếm. Giá trị dùng chung giữa các request: chỉ đọc, không sửa.
    """
    return cached_list(db, "icd-links", lambda: article_icd_links(db))


def snapshot(db):
    engine = db.get_bind()
    with _lock:
        cached = _cache.get(engine)
        if cached and monotonic() - cached.created < MAX_AGE:
            _cache.move_to_end(engine)
            return cached
        postings = defaultdict(set)
        for identity, name, english, aliases in db.execute(select(
            Disease.id, Disease.name, Disease.english_name, Disease.aliases
        )):
            folk = GUIDES.get(english, {}).get('aka', [])
            terms = [name or '', english or '', *folk, *(a for a in (aliases or [])
                if isinstance(a, str) and not a.startswith(('merged-id:', 'merged-slug:', 'chapter:', 'kind:', 'article-columns:', 'hidden:', 'icd-parent:')))]
            for word in set(re.findall(r'\w+', normalize(' '.join(terms)))):
                postings[word].add(identity)
        for identity, title in db.execute(select(MedicalDocument.disease_id, MedicalDocument.title).where(
            MedicalDocument.slug.startswith(PREFIX), MedicalDocument.published == True
        )):
            for word in set(re.findall(r'\w+', normalize(title))):
                postings[word].add(identity)
        value = Snapshot(monotonic(), sorted(postings), dict(postings), article_icd_links(db))
        _cache[engine] = value
        while len(_cache) > 4:
            _cache.popitem(last=False)
        return value


def matching_ids(db, ids):
    """A single JSON parameter avoids SQL Server's 2100-parameter limit."""
    ids = sorted(ids)
    if len(ids) <= 500:
        return Disease.id.in_(ids)
    payload = json.dumps(ids)
    dialect = db.get_bind().dialect.name
    if dialect in ('mssql', 'sqlite'):
        rows = (func.openjson(payload) if dialect == 'mssql' else func.json_each(payload)).table_valued('value')
        return Disease.id.in_(select(cast(rows.c.value, Integer)))
    if dialect == 'postgresql':
        from sqlalchemy import JSON
        return Disease.id.in_(select(cast(func.json_array_elements_text(cast(payload, JSON)), Integer)))
    return Disease.id.in_(ids)


def source_code_ids(db, query, links):
    """ICD codes are exact metadata matches, never substring guesses in prose."""
    value = query.strip().upper()
    if not re.fullmatch(r'(?=.*[0-9])[A-Z0-9]{2}[A-Z0-9.]{1,10}', value):
        return set()
    def json_code(column, path):
        dialect = db.get_bind().dialect.name
        if dialect == 'mssql':
            return func.json_value(case((func.isjson(column) == 1, column), else_='{}'), path)
        if dialect == 'postgresql':
            from sqlalchemy import JSON
            result = cast(case((column.startswith('{'), column), else_='{}'), JSON)
            for key in path.removeprefix('$.').split('.'):
                result = result[key]
            return result.as_string()
        return func.json_extract(case((func.json_valid(column) == 1, column), else_='{}'), path)
    documents = select(MedicalDocument.disease_id).join(
        DocumentVersion, DocumentVersion.document_id == MedicalDocument.id
    ).where(MedicalDocument.slug.startswith(SOURCE_PREFIX),
            DocumentVersion.version == MedicalDocument.version,
            func.upper(json_code(DocumentVersion.content, '$.source.code')) == value)
    result = set(db.scalars(select(Disease.id).where(
        Disease.review_status == 'icd_classification',
        func.upper(json_code(Disease.details, '$.code')) == value)))
    result.update(db.scalars(documents))
    result.update(aid for aid, link in links.items() if link.get('code') and link['code'].upper() == value)
    return result


@event.listens_for(Session, 'before_flush')
def mark_library_changes(session, *_):
    if any(isinstance(row, (Disease, MedicalDocument, DocumentVersion, Symptom, DiseaseSymptom, Reference))
           for row in (*session.new, *session.dirty, *session.deleted)):
        session.info['_library_index_dirty'] = True


@event.listens_for(Session, 'after_commit')
def invalidate_library(session):
    if session.info.pop('_library_index_dirty', False):
        with _lock:
            engine = session.get_bind()
            _cache.pop(engine, None)
            for slot in [slot for slot in _lists if slot[0] is engine]:
                _lists.pop(slot, None)


@event.listens_for(Session, 'do_orm_execute')
def mark_bulk_library_changes(state):
    if state.is_insert or state.is_update or state.is_delete:
        table = getattr(state.statement, 'table', None)
        if getattr(table, 'name', None) in {
            'tbldiseases', 'tblmedical_documents', 'tbldocument_versions',
            'tblsymptoms', 'tbldisease_symptoms', 'tblmedical_references',
        }:
            state.session.info['_library_index_dirty'] = True


@event.listens_for(Session, 'after_rollback')
def discard_library_changes(session):
    session.info.pop('_library_index_dirty', None)
