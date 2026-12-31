"""Ảnh đại diện: mỗi tài khoản một tệp WebP vuông, đặt cạnh kho ảnh, không cần cột trong CSDL."""

import io
import os
from uuid import uuid4

from PIL import Image, ImageOps

from app.modules.images.image_store import storage_root

SIDE = 320


def avatar_path(user_id):
    return storage_root() / "avatars" / f"{int(user_id)}.webp"


def avatar_url(user_id):
    """Địa chỉ ảnh kèm thời điểm sửa, để đổi ảnh xong trình duyệt tải lại ngay; None nếu chưa có ảnh."""
    try:
        return f"/api/v1/auth/avatar?v={avatar_path(user_id).stat().st_mtime_ns}"
    except FileNotFoundError:
        return None


def save_avatar(user_id, image):
    """Cắt vuông ở giữa, thu nhỏ rồi ghi đè ảnh cũ. Ghi ra tệp tạm trước để không bao giờ có tệp dở."""
    stream = io.BytesIO()
    ImageOps.fit(image, (SIDE, SIDE), Image.Resampling.LANCZOS).save(stream, format="WEBP", quality=86)
    path = avatar_path(user_id)
    path.parent.mkdir(parents=True, exist_ok=True)
    draft = path.with_name(f"{path.stem}-{uuid4().hex}.tmp")
    try:
        draft.write_bytes(stream.getvalue())
        os.replace(draft, path)
    finally:
        draft.unlink(missing_ok=True)


def delete_avatar(user_id):
    avatar_path(user_id).unlink(missing_ok=True)
