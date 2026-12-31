import hashlib
from app.modules.library.identifiers import find_record
from sqlalchemy import select
from app.database.connection import SessionLocal, MedicalDocument, DocumentVersion, Disease, Reference


def seed_documents():
    with SessionLocal() as db:
        # Upgrade existing MVP installations once, without re-creating hidden documents.
        if db.scalar(select(MedicalDocument.id).limit(1)):
            return
        for ref in db.scalars(select(Reference)).all():
            disease = find_record(db, Disease, ref.disease_id)
            content = disease.summary + "\n\n" + disease.details + "\n\n" + disease.risk_factors
            document = MedicalDocument(
                slug=ref.slug,
                disease_id=disease.id,
                title=ref.title,
                publisher=ref.publisher,
                source_url=ref.url,
                usage_note=ref.usage_note,
                published=disease.published,
                version=1,
            )
            db.add(document)
            db.flush()
            db.add(
                DocumentVersion(
                    document_id=document.id,
                    version=1,
                    title=document.title,
                    publisher=document.publisher,
                    source_url=document.source_url,
                    usage_note=document.usage_note,
                    content=content,
                    checksum=hashlib.sha256(content.encode()).hexdigest(),
                    editor_id=None,
                )
            )
        db.commit()


def document_checksums(db, docs):
    """Checksum của phiên bản hiện hành cho nhiều tài liệu trong một truy vấn (không tải nội dung)."""
    wanted = {(doc.id, doc.version) for doc in docs}
    if not wanted:
        return {}
    rows = db.execute(
        select(DocumentVersion.document_id, DocumentVersion.version, DocumentVersion.checksum).where(
            DocumentVersion.document_id.in_([doc_id for doc_id, _ in wanted])
        )
    )
    return {doc_id: checksum for doc_id, version, checksum in rows if (doc_id, version) in wanted}


def serialize_documents(docs, db):
    """Nhiều tài liệu kèm nội dung: đọc các phiên bản hiện hành trong một truy vấn thay vì từng cái."""
    docs = list(docs)
    versions = {}
    for offset in range(0, len(docs), 500):
        for version in db.scalars(
            select(DocumentVersion)
            .join(MedicalDocument, MedicalDocument.id == DocumentVersion.document_id)
            .where(
                DocumentVersion.document_id.in_([doc.id for doc in docs[offset : offset + 500]]),
                DocumentVersion.version == MedicalDocument.version,
            )
        ):
            versions[version.document_id] = version
    return [serialize_document(doc, db, True, version=versions.get(doc.id)) for doc in docs]


def serialize_document(doc, db, include_content=False, checksums=None, version=None):
    # Danh sách truyền sẵn checksums hoặc version để tránh một truy vấn cho mỗi tài liệu.
    if version is None and (include_content or checksums is None):
        version = db.scalar(
            select(DocumentVersion).where(
                DocumentVersion.document_id == doc.id, DocumentVersion.version == doc.version
            )
        )
    value = {
        key: getattr(doc, key)
        for key in [
            "id",
            "disease_id",
            "title",
            "publisher",
            "source_url",
            "usage_note",
            "published",
            "version",
        ]
    }
    value["updated_at"] = doc.updated_at.isoformat()
    value["checksum"] = (
        checksums.get(doc.id) if checksums is not None else (version.checksum if version else None)
    )
    if include_content:
        value["content"] = version.content if version else ""
    return value
