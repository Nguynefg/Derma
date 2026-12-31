"""Auth HTTP endpoints."""

from fastapi import APIRouter, Depends, File, HTTPException, Request, Response, UploadFile
from fastapi.responses import FileResponse
from sqlalchemy import select, delete
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from app.database.connection import get_db, User, LoginSession
from app.core.security import hash_password, verify_password, rate_limit
from app.core.password_policy import valid_new_password, PASSWORD_REQUIREMENT
from app.modules.auth.dependencies import get_user, public_user, start_session
from pydantic import BaseModel, Field, ConfigDict
from app.database.models import Bookmark, Disease
from app.modules.library.catalog import serialize_disease, preload_disease_relations
from app.modules.library.search_index import cached_icd_links
from app.modules.library.identifiers import find_record
from app.modules.images.image_analysis import MAX_BYTES, decode_image
from app.modules.profile.avatars import avatar_path, delete_avatar, save_avatar

router = APIRouter()


class ProfileEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)


class PasswordEdit(BaseModel):
    model_config = ConfigDict(extra="forbid")
    current_password: str = Field(min_length=1, max_length=128)
    new_password: str = Field(min_length=6, max_length=128)


@router.patch("/api/v1/auth/profile")
def edit_profile(body: ProfileEdit, db: Session = Depends(get_db), user: User = Depends(get_user)):
    name = body.name.strip()
    if not name:
        raise HTTPException(422, "Vui lòng nhập tên của bạn.")
    user.name = name
    db.commit()
    return {"user": public_user(user, db)}


@router.get("/api/v1/auth/avatar")
def read_avatar(user: User = Depends(get_user)):
    path = avatar_path(user.id)
    if not path.is_file():
        raise HTTPException(404, "Chưa có ảnh đại diện.")
    return FileResponse(path, media_type="image/webp", headers={"Cache-Control": "no-store"})


@router.put("/api/v1/auth/avatar")
def edit_avatar(
    request: Request,
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    user: User = Depends(get_user),
):
    rate_limit(request, "avatar", 20)
    image, _, _ = decode_image(file.file.read(MAX_BYTES + 1))
    save_avatar(user.id, image)
    return {"user": public_user(user, db)}


@router.delete("/api/v1/auth/avatar")
def remove_avatar(db: Session = Depends(get_db), user: User = Depends(get_user)):
    delete_avatar(user.id)
    return {"user": public_user(user, db)}


@router.post("/api/v1/auth/password")
def change_password(
    body: PasswordEdit,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
    user: User = Depends(get_user),
):
    rate_limit(request, "password", 5)
    if not verify_password(body.current_password, user.password_hash):
        raise HTTPException(400, "Mật khẩu hiện tại không đúng.")
    if not valid_new_password(body.new_password):
        raise HTTPException(422, PASSWORD_REQUIREMENT)
    if body.new_password == body.current_password:
        raise HTTPException(422, "Mật khẩu mới phải khác mật khẩu hiện tại.")
    user.password_hash = hash_password(body.new_password)
    db.execute(delete(LoginSession).where(LoginSession.user_id == user.id))
    # Rotate this browser's cookie and CSRF; all other sessions stay revoked.
    return start_session(user, db, response, request)


@router.get("/api/v1/bookmarks")
def bookmarks(db: Session = Depends(get_db), user: User = Depends(get_user)):
    rows = db.scalars(
        select(Disease)
        .join(Bookmark, Bookmark.disease_id == Disease.id)
        .where(Bookmark.user_id == user.id, Disease.published == True)
        .order_by(Bookmark.created_at.desc(), Disease.id)
    ).all()
    if not rows:
        return []
    preload_disease_relations(db, rows)
    links = cached_icd_links(db)
    return [serialize_disease(row, db, links) for row in rows]


@router.put("/api/v1/bookmarks/{disease_id}", status_code=204)
def save_bookmark(disease_id: int, db: Session = Depends(get_db), user: User = Depends(get_user)):
    disease = find_record(db, Disease, str(disease_id))
    if not disease or not disease.published:
        raise HTTPException(404, "Không tìm thấy bài viết.")
    if not db.get(Bookmark, (user.id, disease_id)):
        db.add(Bookmark(user_id=user.id, disease_id=disease_id))
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            if not db.get(Bookmark, (user.id, disease_id)):
                raise


@router.delete("/api/v1/bookmarks/{disease_id}", status_code=204)
def remove_bookmark(disease_id: int, db: Session = Depends(get_db), user: User = Depends(get_user)):
    if not 0 < disease_id <= 2147483647:
        raise HTTPException(404, "Không tìm thấy bài viết.")
    db.execute(
        delete(Bookmark).where(Bookmark.user_id == user.id, Bookmark.disease_id == disease_id)
    )
    db.commit()


