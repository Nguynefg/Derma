"""Kho ảnh riêng: lưu, xem, xóa, giới hạn quyền."""

import io
import random

from PIL import Image

from tests.conftest import PASSWORD


def noisy_png(seed, size=(300, 300), fmt="PNG"):
    rng = random.Random(seed)
    image = Image.new("RGB", size)
    image.putdata([(170 + rng.randint(-40, 40), 110 + rng.randint(-30, 30), 95)
                   for _ in range(size[0] * size[1])])
    stream = io.BytesIO()
    image.save(stream, format=fmt)
    return stream.getvalue()


def save(client, csrf, png):
    return client.post("/api/v1/images/analyze", headers={"X-CSRF-Token": csrf},
                       files={"file": ("a.png", png, "image/png")},
                       data={"save_image": "true", "allow_external_ai": "false"})


def test_save_view_delete_image(client, user):
    _, csrf = user
    response = save(client, csrf, noisy_png(10))
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["stored"] is True and data["metadata_removed"] is True
    record_id = data["image_record_id"]
    files = client.get(f"/api/v1/images/records/{record_id}/file")
    assert files.status_code == 200 and files.headers["content-type"] == "image/png"
    # Ảnh da riêng tư: trình duyệt không được lưu lại, kể cả trên máy dùng chung.
    assert files.headers["cache-control"] == "no-store"
    assert client.delete(f"/api/v1/images/records/{record_id}",
                         headers={"X-CSRF-Token": csrf}).status_code == 204
    assert client.get(f"/api/v1/images/records/{record_id}/file").status_code == 404


def test_other_user_cannot_view_image(client, user):
    _, csrf = user
    record_id = save(client, csrf, noisy_png(11)).json()["image_record_id"]
    client.cookies.clear()
    client.post("/api/v1/auth/register",
                json={"email": "khac-anh@example.com", "password": PASSWORD})
    assert client.get(f"/api/v1/images/records/{record_id}/file").status_code == 404


def test_admin_cannot_open_private_image(client, admin):
    """Ảnh riêng chưa có nhãn: admin không xem, xóa hay gắn nhãn được. Có nhãn chờ duyệt thì được."""
    from app.database.connection import SessionLocal
    from app.database.models import Disease, ImageRecord
    from sqlalchemy import select

    admin_cookies = dict(client.cookies)
    client.cookies.clear()
    other = client.post("/api/v1/auth/register",
                        json={"email": "chu-anh@example.com", "password": PASSWORD}).json()
    record_id = save(client, other["csrf"], noisy_png(12)).json()["image_record_id"]
    client.cookies.clear()
    client.cookies.update(admin_cookies)
    headers = {"X-CSRF-Token": admin[1]}
    url = f"/api/v1/images/records/{record_id}"
    with SessionLocal() as db:
        topic = db.scalar(select(Disease.id).where(Disease.published == True))  # noqa: E712
    label = {"disease_id": str(topic), "is_reference": True}
    assert client.get(url + "/file").status_code == 404
    assert client.delete(url, headers=headers).status_code == 404
    assert client.put(f"/api/v1/admin/image-records/{record_id}", headers=headers, json=label).status_code == 404
    with SessionLocal() as db:
        db.get(ImageRecord, int(record_id)).disease_id = topic
        db.commit()
    assert client.get(url + "/file").status_code == 200


def test_save_requires_login(client):
    client.cookies.clear()
    response = client.post("/api/v1/images/analyze",
                           files={"file": ("a.png", noisy_png(12), "image/png")},
                           data={"save_image": "true"})
    assert response.status_code == 401


def test_jpeg_and_webp_accepted_gif_rejected(client):
    client.cookies.clear()
    for fmt, mime in [("JPEG", "image/jpeg"), ("WEBP", "image/webp")]:
        response = client.post("/api/v1/images/check",
                               files={"file": ("a", noisy_png(13, fmt=fmt), mime)})
        assert response.status_code == 200, fmt
    gif = io.BytesIO()
    Image.new("RGB", (300, 300)).save(gif, format="GIF")
    response = client.post("/api/v1/images/check", files={"file": ("a.gif", gif.getvalue(), "image/gif")})
    assert response.status_code == 415


def test_crop_validation(client):
    client.cookies.clear()
    files = {"file": ("a.png", noisy_png(14, size=(600, 600)), "image/png")}
    ok = client.post("/api/v1/images/analyze", files=files,
                     data={"crop": '{"x":0.1,"y":0.1,"width":0.5,"height":0.5}'})
    assert ok.status_code == 200 and ok.json()["crop"]["width"] == 300
    files = {"file": ("a.png", noisy_png(14, size=(600, 600)), "image/png")}
    outside = client.post("/api/v1/images/analyze", files=files,
                          data={"crop": '{"x":0.8,"y":0,"width":0.5,"height":0.5}'})
    assert outside.status_code == 422


def test_dark_image_stops_before_model(client):
    client.cookies.clear()
    stream = io.BytesIO()
    Image.new("RGB", (300, 300), (0, 0, 0)).save(stream, format="PNG")
    data = client.post("/api/v1/images/analyze",
                       files={"file": ("a.png", stream.getvalue(), "image/png")}).json()
    assert data["status"] == "quality_review_required"
    assert data["stored"] is False


def test_model_catalog_endpoints(client):
    assert client.get("/api/v1/images/labels").status_code == 200
    catalog = client.get("/api/v1/images/catalog").json()
    assert catalog["catalog"]["published_topics"] > 0


def test_same_image_is_saved_once(client, user):
    """Phân tích lại cùng ảnh thì dùng lại bản đã lưu; ảnh khác vẫn lưu riêng."""
    _, csrf = user
    first = save(client, csrf, noisy_png(20)).json()
    again = save(client, csrf, noisy_png(20)).json()
    other = save(client, csrf, noisy_png(21)).json()
    assert again["stored"] is True and again["image_record_id"] == first["image_record_id"]
    assert other["image_record_id"] != first["image_record_id"]
    assert len(client.get("/api/v1/images/records").json()) == 2


def test_full_store_still_returns_result(client, user, monkeypatch):
    """Kho đã đủ ảnh: vẫn có kết quả phân tích, chỉ báo là không lưu được."""
    import app.modules.images.image_store as image_store

    monkeypatch.setattr(image_store, "ACCOUNT_IMAGE_LIMIT", 1)
    _, csrf = user
    saved = save(client, csrf, noisy_png(22)).json()
    response = save(client, csrf, noisy_png(23))
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["stored"] is False and data["storage_full"] is True and data["message"]
    # Ảnh đã lưu từ trước vẫn nhận ra khi kho đầy.
    assert save(client, csrf, noisy_png(22)).json()["image_record_id"] == saved["image_record_id"]
