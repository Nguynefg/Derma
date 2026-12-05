"""Image upload validation without a trained model."""

import io

from PIL import Image


def png_bytes(size=(64, 64), color=(200, 120, 110)):
    stream = io.BytesIO()
    Image.new("RGB", size, color).save(stream, format="PNG")
    return stream.getvalue()


def test_image_check_rejects_too_small(client):
    response = client.post(
        "/api/v1/images/check", files={"file": ("skin.png", png_bytes(), "image/png")}
    )
    assert response.status_code == 422


def test_image_check_accepts_valid_png(client):
    response = client.post(
        "/api/v1/images/check",
        files={"file": ("skin.png", png_bytes(size=(320, 320)), "image/png")},
    )
    assert response.status_code == 200, response.text


def test_image_check_rejects_non_image(client):
    response = client.post(
        "/api/v1/images/check", files={"file": ("note.png", b"not an image", "image/png")}
    )
    assert response.status_code == 422


def test_saved_images_require_login(client):
    client.cookies.clear()
    assert client.get("/api/v1/images/records").status_code == 401
