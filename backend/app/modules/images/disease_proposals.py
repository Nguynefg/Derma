"""Persist unpublished AI topics, never clinical diagnoses or training labels."""
import hashlib
import json
import re
from datetime import datetime, timezone

from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError

from app.data.article_guides import GUIDES
from app.database.models import Disease, MedicalDocument, DocumentVersion
from app.modules.assistant.external import ProposedDisease
from app.modules.images.article_draft import start_draft
from app.modules.library.catalog import normalize

STATUS = 'ai_proposed'
PREFIX = 'ai-image-proposal-'


def canonical(value):
    return ' '.join(normalize(value).split()).strip(' .,-;')


def name_parts(value):
    """Tên đầy đủ, cùng phần ngoài và trong ngoặc: "Nodular prurigo (Sẩn ngứa cục)".

    Phần chỉ có một từ ("chân", "eczema") quá chung nên không dùng để so khớp."""
    parts = re.split(r'[()]', value or '')
    loose = {canonical(part) for part in parts} if len(parts) > 1 else set()
    return {canonical(value)} | {part for part in loose if ' ' in part}


def find_existing(candidate, db):
    """Chủ đề đã có trong thư viện: khớp đúng tên trước, rồi mới tới tên gọi khác nếu chỉ một bài khớp."""
    names = {canonical(candidate.name), canonical(candidate.english_name)}
    wide = name_parts(candidate.name) | name_parts(candidate.english_name)
    loose = []
    # Match all names and non-metadata aliases, including unpublished proposals.
    for row in db.execute(select(
        Disease.id, Disease.name, Disease.english_name, Disease.aliases, Disease.review_status
    )).all():
        existing = {canonical(row.name), canonical(row.english_name)}
        existing.update(canonical(a.removeprefix('vi:')) for a in (row.aliases or [])
                        if isinstance(a, str) and (':' not in a or a.startswith('vi:')))
        if names & existing:
            return row
        existing |= name_parts(row.name) | name_parts(row.english_name)
        existing.update(canonical(a) for a in (GUIDES.get(row.english_name) or {}).get('aka', []))
        if wide & existing:
            loose.append(row)
    return loose[0] if len(loose) == 1 else None


def save_disease_proposal(result, db, record=None):
    """Link the image to the topic Gemini named; create an unpublished proposal if missing.

    Labels are always suggestions (is_reference=False) until an administrator confirms them.
    Runs for guests too: the image then has no owner and is only visible to administrators.
    """
    external = result.get('external_result') or result
    if not external.get('proposed_disease'):
        return {'status': 'not_created', 'reason': 'no_clear_disease_topic'}
    try:
        candidate = ProposedDisease.model_validate(external['proposed_disease'])
    except (ValidationError, TypeError):
        return {'status': 'not_created', 'reason': 'invalid_proposal'}
    names = {canonical(candidate.name), canonical(candidate.english_name)}
    if not all(names):
        return {'status': 'not_created', 'reason': 'invalid_proposal'}
    if found := find_existing(candidate, db):
        # Ảnh lưu từ trước có thể đã được admin duyệt làm ảnh mẫu: giữ nguyên nhãn đó.
        if record and not record.is_reference:
            record.disease_id = found.id
            record.is_reference = False
            db.commit()
        if found.review_status == STATUS:
            start_draft(found.id)  # Bỏ qua nếu đã có bài nháp.
        return {'status': 'already_exists', 'disease_id': found.id, 'name': found.name,
                'pending_review': found.review_status == STATUS, 'image_labeled': record is not None}
    slug = PREFIX + hashlib.sha256(canonical(candidate.english_name).encode()).hexdigest()[:40]
    disease = Disease(slug=slug, name=candidate.name.strip(), english_name=candidate.english_name.strip(),
        category='Da liễu', summary=candidate.summary.strip(),
        details='Đề xuất chủ đề từ phân tích ảnh bằng AI, chưa được biên tập viên xác minh. Không phải chẩn đoán.',
        risk_factors='', prevention='', aliases=['ai-proposed:v1'], published=False, review_status=STATUS)
    sources = [{key: str(source.get(key, ''))[:1000] for key in ('title', 'url')}
               for source in external.get('external_sources', [])[:10]
               if isinstance(source, dict) and str(source.get('url', '')).startswith(('https://', 'http://'))]
    try:
        db.add(disease)
        db.flush()
        metadata = {'origin': 'image-ai-proposal', 'label_status': 'unverified',
                    'disease_name': disease.name, 'english_name': disease.english_name,
                    'sources': sources, 'image_record_id': record.id if record else None,
                    'created_at': datetime.now(timezone.utc).isoformat()}
        document = MedicalDocument(slug=PREFIX + str(disease.id), disease_id=disease.id,
            title='Đề xuất AI: ' + disease.name, publisher='Đề xuất tự động, chờ biên tập',
            source_url=sources[0]['url'] if sources else '', usage_note='Không phải nguồn y khoa đã xác minh.',
            published=False, version=1)
        db.add(document)
        db.flush()
        content = json.dumps(metadata, ensure_ascii=False)
        db.add(DocumentVersion(document_id=document.id, version=1, title=document.title,
            publisher=document.publisher, source_url=document.source_url, usage_note=document.usage_note,
            content=content, checksum=hashlib.sha256(content.encode()).hexdigest(), editor_id=None))
        if record and not record.is_reference:
            record.disease_id = disease.id
            record.is_reference = False
        db.commit()
        start_draft(disease.id)
        return {'status': 'pending_review', 'disease_id': disease.id, 'name': disease.name,
                'image_labeled': record is not None}
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(Disease).where(Disease.slug == slug))
        if existing:
            return {'status': 'already_exists', 'disease_id': existing.id, 'pending_review': existing.review_status == STATUS}
        raise
