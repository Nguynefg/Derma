"""Images HTTP endpoints."""

import logging
from concurrent.futures import ThreadPoolExecutor
from typing import Literal
from fastapi import APIRouter, Depends, HTTPException, Request, UploadFile, File, Form
from fastapi.responses import FileResponse
from pydantic import BaseModel, Field
from app.modules.library.identifiers import find_record
from sqlalchemy import select, func
from sqlalchemy.orm import Session
from app.database.connection import get_db
from app.database.models import ImageRecord, Disease, User, AuditLog
from app.modules.auth.dependencies import get_user, get_admin
from app.core.security import rate_limit
from app.modules.images.image_analysis import Crop, decode_image, inspect_quality
from app.modules.images.image_model import public_status, analyze_with_model
from app.modules.images.image_catalog import catalog_coverage, match_model_result
from app.modules.images.image_store import (
    ImageStoreFull, store_image, reference_result, image_path, discard_image, review_queue_full,
    purge_stale_review_images,
)
from app.modules.images.image_gemini import analyze_with_gemini
from app.modules.assistant.external import external_answer
from app.modules.images.disease_proposals import save_disease_proposal
from app.modules.images.article_draft import has_draft, write_draft
from app.modules.images.image_scope import verify_skin_scope, quality_block
from app.modules.images.vision_labels import ObservationContext, LABELS, SITES, photo_scope
from app.database.models import Symptom
from app.modules.library.specialties import supports_photo

router = APIRouter()
logger = logging.getLogger(__name__)
# Gemini kiểm tra phạm vi chạy trong luồng riêng để không phải chờ nó rồi mới chạy mô hình.
_scope_pool = ThreadPoolExecutor(max_workers=4, thread_name_prefix="image-scope")
SCOPE_WAIT_SECONDS = 20  # verify_skin_scope tự hết hạn sau 15 s; chờ thêm một chút cho mạng.


@router.get("/api/v1/images/labels")
def image_labels(db: Session = Depends(get_db)):
    topics = db.scalars(
        select(Disease).where(Disease.published == True).order_by(Disease.name)
    ).all()
    return {
        "labels": [
            {"id": s.slug, "name": s.name}
            for s in db.scalars(select(Symptom).order_by(Symptom.name))
            if s.slug in LABELS
        ],
        "sites": [{"id": code, "name": name} for code, name in SITES.items()],
        "topics": [
            {
                "id": d.id,
                "name": d.name,
                "english_name": d.english_name,
                "category": d.category,
                "scope": photo_scope(d.slug),
            }
            for d in topics
            if supports_photo(d)
        ],
        "notice": "Danh mục tham khảo cho AI, không phải danh sách bệnh đã được mô hình kiểm định nhận diện.",
    }


@router.get("/api/v1/models/status")
def model_status():
    return {
        "image_model": public_status(),
        "image_quality": {"status": "available", "version": "quality-heuristics-v1"},
        "retrieval": "keyword-v1",
        "symptoms": "topic-overlap-v1",
        "questions": "bm25-extractive-v1",
    }


@router.get("/api/v1/images/catalog")
def image_catalog(db: Session = Depends(get_db)):
    return {
        "model": public_status(),
        "catalog": catalog_coverage(db),
        "reference_images": db.scalar(
            select(func.count()).select_from(ImageRecord).where(ImageRecord.is_reference == True)
        ),
    }


@router.post("/api/v1/images/check")
def check_image(request: Request, file: UploadFile = File(...)):
    rate_limit(request, "image", 10)
    try:
        image, metadata, transparency = decode_image(file.file.read(5 * 1024 * 1024 + 1))
        return {
            "status": "model_unavailable",
            "file_valid": True,
            **metadata,
            "stored": False,
            "quality": inspect_quality(image, transparency),
            "message": "Đã kiểm tra tệp và chất lượng kỹ thuật; không có kết luận bệnh lý. Ảnh không được lưu.",
        }
    finally:
        file.file.close()


@router.post("/api/v1/images/analyze")
def analyze_image(
    request: Request,
    file: UploadFile = File(...),
    image_type: Literal["clinical", "dermoscopy"] = Form("clinical"),
    crop: str | None = Form(None),
    analysis_mode: Literal["ai", "reference", "gemini"] = Form("ai"),
    save_image: bool = Form(False),
    observations: str | None = Form(None),
    allow_external_ai: bool = Form(False),
    question: str = Form("", max_length=4000),
    db: Session = Depends(get_db),
):
    rate_limit(request, "image", 10)
    try:
        user = get_user(request, db) if save_image else None
        context = None
        if observations:
            if len(observations) > 2000:
                raise HTTPException(422, "Thông tin dấu hiệu quá dài.")
            try:
                context = ObservationContext.model_validate_json(observations)
            except ValueError:
                raise HTTPException(422, "Thông tin dấu hiệu không hợp lệ.")
            if len(set(context.label_ids)) != len(context.label_ids) or any(
                i not in LABELS for i in context.label_ids
            ):
                raise HTTPException(422, "Nhãn dấu hiệu không hợp lệ hoặc bị lặp.")
        region = None
        if crop:
            if len(crop) > 500:
                raise HTTPException(422, "Thông tin vùng chọn quá dài.")
            try:
                region = Crop.model_validate_json(crop)
            except ValueError:
                raise HTTPException(422, "Vùng chọn không hợp lệ hoặc vượt ra ngoài ảnh.")
        image, metadata, transparency = decode_image(file.file.read(5 * 1024 * 1024 + 1), region)
        quality = inspect_quality(image, transparency)
        def stopped(status, message):
            return {'file_valid': True, **metadata, 'image_type': image_type,
                    'analysis_mode': analysis_mode, 'stored': False, 'image_record_id': None,
                    'metadata_removed': True, 'quality': quality, 'status': status,
                    'message': message, 'candidates': [], 'scope_checked': status == 'out_of_scope'}

        if quality_block(quality, transparency):
            return stopped('quality_review_required', 'Ảnh chưa đủ rõ. Hãy chụp gần hơn, đủ sáng và lấy nét vùng da cần xem.')
        if analysis_mode == 'gemini' and allow_external_ai is not True:
            raise HTTPException(403, "Cần đồng ý gửi ảnh tới Gemini trước khi phân tích trực tuyến.")
        result = None
        if analysis_mode == 'ai':
            # Bước 1: ảnh đã có trong CSDL (ảnh mẫu được quản trị viên xác nhận).
            known = reference_result(image, image_type, db)
            if known['status'] == 'research_result':
                result = known
        scope_job = None
        if result is None and analysis_mode in {'ai', 'gemini'} and allow_external_ai is True:
            # Chỉ gửi ảnh ra ngoài khi người dùng cho phép. Gemini kiểm tra phạm vi chạy song song
            # với mô hình cục bộ; kết quả mô hình chỉ được dùng khi Gemini không chặn ảnh.
            try:
                rate_limit(request, 'image-scope', 5)
                scope_job = _scope_pool.submit(verify_skin_scope, image.copy())
            except HTTPException:
                scope_job = False

        def scope_stop():
            """Câu trả lời dừng nếu Gemini chặn ảnh; None nếu được đi tiếp."""
            if scope_job is None:
                return None
            try:
                if scope_job is False:
                    raise HTTPException(429, 'Quá nhiều lượt kiểm tra phạm vi.')
                scope = scope_job.result(timeout=SCOPE_WAIT_SECONDS)
            except Exception as error:
                if not isinstance(error, HTTPException):
                    logger.warning('Skin scope check failed: %s', type(error).__name__)
                if analysis_mode == 'gemini':
                    return stopped('scope_unverified', 'Tạm thời chưa xác minh được ảnh có phù hợp để phân tích. Vui lòng thử lại sau hoặc tra cứu bằng triệu chứng.')
                return None  # Gemini lỗi: vẫn dùng mô hình cục bộ.
            if scope.scope == 'not_skin':
                return stopped('out_of_scope', 'Ảnh không phù hợp. Hãy gửi ảnh chụp rõ vùng da bạn muốn kiểm tra.')
            if scope.scope == 'uncertain':
                return stopped('quality_review_required', 'Chưa thấy rõ vùng da cần kiểm tra. Hãy chụp gần hơn, đủ sáng và giữ ảnh rõ nét.')
            return None

        if analysis_mode == 'gemini' and (blocked := scope_stop()):
            return blocked
        if result is not None:
            pass
        elif analysis_mode == "gemini":
            rate_limit(request, "image-gemini", 5)
            result = (
                analyze_with_gemini(image, db, context)
                if context
                else analyze_with_gemini(image, db)
            )
        elif analysis_mode == "reference":
            result = reference_result(image, image_type, db)
        else:
            # Bước 2: mô hình cục bộ, chạy được cả khi không có Gemini.
            result = analyze_with_model(image, image_type, quality, db)
            if blocked := scope_stop():
                return blocked
            result.setdefault("method", "local-image-model")
            if result["status"] == "model_unavailable":
                result["status"] = "unknown"
                result["reason"] = "model_unavailable"
                result["message"] = (
                    "Chưa rõ: mô hình AI chưa sẵn sàng. Ảnh không được chẩn đoán bằng cách tìm ảnh trùng. Cần huấn luyện và cài mô hình trước khi nhận diện ảnh mới."
                )
        result = match_model_result(result, db)
        # Bước 3: CSDL chưa có kết quả dùng được thì chuyển sang Gemini (nếu được phép).
        found = result['status'] == 'research_result' or (
            result['status'] == 'group_result' and bool(result.get('related_articles'))
        )
        if analysis_mode == 'ai' and not found:
            if result['status'] == 'insufficient_confidence':
                reason = 'insufficient_confidence'
            elif result['status'] in {'catalog_mismatch', 'group_result'}:
                reason = 'missing_article'
            else:
                reason = 'model_unavailable'
            uncertain = reason != 'missing_article'
            result['fallback'] = {'status': 'consent_required', 'reason': reason}
            if allow_external_ai is True:
                local = result
                try:
                    rate_limit(request, 'image-gemini', 5)
                    external = external_answer(
                        (question.strip() if isinstance(question, str) and question.strip() else
                         ('Tham khảo ảnh da và tìm nguồn đọc thêm. Mô hình cục bộ chưa đủ độ tin cậy; chưa thể kết luận thư viện có bài tương ứng hay không.'
                          if uncertain else 'Tham khảo ảnh da và tìm nguồn đọc thêm; thư viện chưa có bài liên quan đến nhóm kết quả.')),
                        image_context={'group': local.get('group'), 'local_status': local['status'],
                                       'notice': 'Không có chẩn đoán được xác nhận. Không ép ảnh vào một bệnh.'},
                        image=image,
                    )
                    result = {**local, 'external_result': external,
                              'fallback': {'status': 'used' if external['status'] in {'external_result', 'external_observation'} else 'insufficient_evidence', 'reason': reason}}
                except HTTPException as error:
                    result = {**local, 'fallback': {'status': 'unavailable', 'reason': reason, 'message': str(error.detail),
                                  'model': getattr(error, 'upstream_model', None),
                                  'upstream_status': getattr(error, 'upstream_status', None),
                                  'error_kind': getattr(error, 'error_kind', None)}}
        # Bước 4: lưu ảnh vào tài khoản nếu người dùng chọn. Khi thư viện chưa có bệnh và
        # Gemini nêu được chủ đề, ảnh và nhãn mới luôn được gửi admin duyệt, kể cả với khách.
        record, storage_full = None, False
        if user:
            try:
                record = store_image(image, image_type, user, db)
            except ImageStoreFull:
                storage_full = True  # Vẫn trả kết quả; giao diện báo cần xóa bớt ảnh cũ.
        review_record = None
        if (result.get('external_result') or result).get('proposed_disease'):
            from sqlalchemy.exc import SQLAlchemyError
            try:
                if record is None:
                    purge_stale_review_images(db)
                if record is None and not review_queue_full(db):
                    try:
                        review_record = store_image(image, image_type, None, db)
                    except HTTPException:
                        review_record = None
                result['disease_proposal'] = save_disease_proposal(
                    result, db, record or review_record
                )
            except SQLAlchemyError:
                db.rollback()
                import logging
                logging.getLogger(__name__).exception('Could not persist unpublished AI topic')
                result['disease_proposal'] = {'status': 'not_saved'}
            if review_record and not result['disease_proposal'].get('image_labeled'):
                # Không gắn được nhãn thì không giữ bản ảnh gửi duyệt.
                discard_image(review_record, db)
                review_record = None
        return {
            "file_valid": True,
            **metadata,
            "image_type": image_type,
            "analysis_mode": analysis_mode,
            "stored": record is not None,
            "storage_full": storage_full,
            "image_record_id": record.id if record else None,
            "submitted_for_review": bool(
                (record or review_record) and result.get('disease_proposal', {}).get('image_labeled')
            ),
            "metadata_removed": True,
            "quality": quality,
            **result,
        }
    finally:
        file.file.close()


def record_json(record, db):
    disease = find_record(db, Disease, record.disease_id) if record.disease_id else None
    return {
        "id": record.id,
        "image_type": record.image_type,
        "width": record.width,
        "height": record.height,
        "created_at": record.created_at.isoformat(),
        "is_reference": record.is_reference,
        # Chuỗi, cùng kiểu với mã bệnh ở các API khác.
        "disease_id": str(record.disease_id) if record.disease_id is not None else None,
        "disease_name": disease.name if disease else None,
        # Nhãn gợi ý có thể là chủ đề AI đề xuất chưa xuất bản: admin cần biên soạn trước khi duyệt.
        "disease_published": bool(disease and disease.published),
        "disease_review_status": disease.review_status if disease else None,
        # Chủ đề AI đề xuất đã có bài nháp do AI viết, chờ admin duyệt.
        "disease_ai_draft": bool(disease and has_draft(disease)),
        # Ảnh không có chủ sở hữu là bản hệ thống tự gửi duyệt (kể cả của khách).
        "owner": "user" if record.user_id is not None else "review",
        "label_status": 'confirmed' if record.is_reference else ('suggested' if disease else 'unlabeled'),
        "image_url": "/api/v1/images/records/" + str(record.id) + "/file",
    }


def can_access(record, user):
    """Chủ ảnh, hoặc admin với ảnh cần duyệt. Ảnh riêng chưa có nhãn của người dùng thì admin cũng không mở được."""
    if record.user_id == user.id:
        return True
    return user.role == "admin" and (record.user_id is None or record.disease_id is not None)


@router.get("/api/v1/images/records")
def my_images(db: Session = Depends(get_db), user: User = Depends(get_user)):
    return [
        record_json(row, db)
        for row in db.scalars(
            select(ImageRecord)
            .where(ImageRecord.user_id == user.id)
            .order_by(ImageRecord.created_at.desc())
        )
    ]


@router.get("/api/v1/images/records/{record_id}/file")
def private_image(record_id: str, db: Session = Depends(get_db), user: User = Depends(get_user)):
    record = find_record(db, ImageRecord, record_id)
    if not record or not can_access(record, user):
        raise HTTPException(404, "Không tìm thấy ảnh.")
    path = image_path(record.file_uuid)
    if not path.is_file():
        raise HTTPException(404, "Tệp ảnh không còn tồn tại.")
    return FileResponse(path, media_type="image/png", headers={"Cache-Control": "no-store"})


@router.delete("/api/v1/images/records/{record_id}", status_code=204)
def delete_image(record_id: str, db: Session = Depends(get_db), user: User = Depends(get_user)):
    record = find_record(db, ImageRecord, record_id)
    if not record or not can_access(record, user):
        raise HTTPException(404, "Không tìm thấy ảnh.")
    path = image_path(record.file_uuid)
    # Remove bytes first: a file error leaves the database record available for retry.
    path.unlink(missing_ok=True)
    db.delete(record)
    db.commit()


@router.delete("/api/v1/images/records")
def delete_my_images(db: Session = Depends(get_db), user: User = Depends(get_user)):
    """Xóa toàn bộ ảnh người dùng đã lưu (chỉ ảnh của chính họ, kể cả với quản trị viên)."""
    records = list(db.scalars(select(ImageRecord).where(ImageRecord.user_id == user.id)))
    for record in records:
        # Xóa tệp trước: lỗi tệp thì bản ghi còn lại để thử lại, không thành bản ghi mồ côi.
        image_path(record.file_uuid).unlink(missing_ok=True)
        db.delete(record)
    db.commit()
    return {"deleted": len(records)}


class ReferenceEdit(BaseModel):
    disease_id: str | None = Field(default=None, max_length=60)
    is_reference: bool = False


class BulkDelete(BaseModel):
    ids: list[str] = Field(min_length=1, max_length=500)


@router.post("/api/v1/admin/image-records/delete")
def admin_delete_images(body: BulkDelete, db: Session = Depends(get_db), admin: User = Depends(get_admin)):
    """Admin xóa nhiều ảnh một lần (các ảnh đang hiện theo bộ lọc trong kho ảnh)."""
    # Chỉ ảnh có nhãn (ảnh admin nhìn thấy); ảnh riêng chưa có nhãn của người dùng không bị đụng tới.
    records = [r for r in (find_record(db, ImageRecord, i) for i in dict.fromkeys(body.ids))
               if r and r.disease_id is not None]
    for record in records:
        # Xóa tệp trước: lỗi tệp thì bản ghi còn lại để thử lại, không thành bản ghi mồ côi.
        image_path(record.file_uuid).unlink(missing_ok=True)
        db.delete(record)
    db.add(AuditLog(actor_id=admin.id, action="image_bulk_delete", entity_id="image-records",
                    snapshot={"ids": [str(r.id) for r in records]}))
    db.commit()
    return {"deleted": len(records)}


@router.get("/api/v1/admin/image-records")
def admin_images(db: Session = Depends(get_db), admin: User = Depends(get_admin)):
    # Chỉ ảnh có nhãn: chờ duyệt (nhãn gợi ý) và ảnh mẫu. Ảnh riêng chưa có nhãn của người dùng
    # không hiện với admin; người dùng tự quản lý trong tài khoản.
    newest = ImageRecord.created_at.desc()
    rows = db.scalars(
        select(ImageRecord).where(ImageRecord.disease_id.is_not(None)).order_by(newest).limit(500)
    )
    return [record_json(row, db) for row in rows]


@router.post("/api/v1/admin/diseases/{disease_id}/ai-draft")
def ai_draft(disease_id: str, db: Session = Depends(get_db), admin: User = Depends(get_admin)):
    """Viết (lại) bài nháp AI cho chủ đề AI đề xuất chưa có bài; chờ đến khi xong."""
    disease = find_record(db, Disease, disease_id)
    if not disease or disease.review_status != "ai_proposed" or disease.published:
        raise HTTPException(422, "Chỉ viết bài nháp cho chủ đề AI đề xuất chưa xuất bản.")
    if has_draft(disease):
        return {"status": "exists"}
    if not write_draft(disease.id):
        raise HTTPException(502, "AI chưa tìm được nguồn để viết bài. Hãy thử lại sau.")
    return {"status": "created"}


@router.put("/api/v1/admin/image-records/{record_id}")
def label_image(
    record_id: str,
    body: ReferenceEdit,
    db: Session = Depends(get_db),
    admin: User = Depends(get_admin),
):
    record = find_record(db, ImageRecord, record_id)
    if not record or not can_access(record, admin):
        raise HTTPException(404, "Không tìm thấy ảnh.")
    if body.is_reference:
        disease = find_record(db, Disease, body.disease_id) if body.disease_id else None
        # Bài chưa xuất bản (kể cả chủ đề AI đề xuất) duyệt sẵn được: đối chiếu ảnh (reference_result) vẫn bỏ qua chủ đề
        # chưa xuất bản, nên ảnh mẫu chỉ có hiệu lực khi bài được xuất bản.
        if not disease or not (disease.published or disease.review_status != 'icd_classification'):
            raise HTTPException(422, "Chọn bệnh lý đang xuất bản trước khi dùng làm ảnh mẫu.")
        if not supports_photo(disease):
            raise HTTPException(
                422,
                "Bệnh này cần tra cứu bằng thông tin lâm sàng, không dùng làm nhãn ảnh chụp thông thường.",
            )
        if not image_path(record.file_uuid).is_file():
            raise HTTPException(422, "Tệp ảnh không còn tồn tại.")
    before = {"disease_id": record.disease_id, "is_reference": record.is_reference}
    record.disease_id = disease.id if body.is_reference else None
    record.is_reference = body.is_reference
    db.add(
        AuditLog(
            actor_id=admin.id,
            action="image_label",
            entity_id=str(record.id),
            snapshot={
                "before": before,
                "after": {"disease_id": record.disease_id, "is_reference": record.is_reference},
            },
        )
    )
    db.commit()
    return record_json(record, db)
