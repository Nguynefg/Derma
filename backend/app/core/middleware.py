"""Request limits and response security headers."""

import re
import os
from fastapi import Request
from fastapi.responses import JSONResponse
from app.core.config import ORIGINS
from starlette.datastructures import MutableHeaders
from starlette.middleware.gzip import GZipMiddleware


class PublicCompression:
    """Compress public payloads; keep authentication and AI streams untouched."""

    def __init__(self, app):
        self.app = app
        self.compressed = GZipMiddleware(app, minimum_size=1000, compresslevel=5)

    async def __call__(self, scope, receive, send):
        path = scope.get("path", "")
        # Ảnh WebP và phông WOFF2 đã nén sẵn: nén lại chỉ tốn thời gian của máy chủ.
        public = path.startswith("/assets/") and path.endswith((".js", ".css", ".svg")) or path in {
            "/api/v1/diseases", "/api/v1/library/search", "/api/v1/symptoms", "/api/v1/documents",
        }
        target = self.compressed if scope["type"] == "http" and public else self.app
        await target(scope, receive, send)


class BoundedBody:
    """Enforce size before multipart parsing, including chunked requests."""

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http" or scope["method"] in {"GET", "HEAD", "OPTIONS"}:
            return await self.app(scope, receive, send)
        chunks, total = [], 0
        while True:
            message = await receive()
            if message["type"] == "http.disconnect":
                return
            chunk = message.get("body", b"")
            total += len(chunk)
            if total > 6 * 1024 * 1024:
                return await JSONResponse({"detail": "Yêu cầu quá lớn."}, status_code=413)(
                    scope, receive, send
                )
            chunks.append(chunk)
            if not message.get("more_body", False):
                break
        body, consumed = b"".join(chunks), False

        async def bounded_receive():
            nonlocal consumed
            if not consumed:
                consumed = True
                return {"type": "http.request", "body": body, "more_body": False}
            return await receive()

        await self.app(scope, bounded_receive, send)


class Safeguards:
    """Chặn yêu cầu sai nguồn hoặc quá lớn; thêm tiêu đề bảo mật và quy tắc lưu đệm cho mọi phản hồi.

    Viết thẳng theo ASGI thay vì app.middleware("http"): với cách kia, trình duyệt bỏ dở việc tải một
    tệp (rời trang giữa chừng) làm máy chủ in ra lỗi "No response returned" dài cả trang dù vô hại.
    """

    def __init__(self, app):
        self.app = app

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        request = Request(scope)

        async def send_secured(message):
            if message["type"] == "http.response.start":
                secure_headers(request, message["status"], MutableHeaders(scope=message))
            await send(message)

        await (refusal(request) or self.app)(scope, receive, send_secured)


def refusal(request):
    """Phản hồi từ chối, hoặc None nếu yêu cầu được đi tiếp."""
    if request.method in {"GET", "HEAD", "OPTIONS"}:
        return None
    origin = request.headers.get("origin")
    if origin and origin not in ORIGINS:
        return JSONResponse({"detail": "Nguồn yêu cầu không được phép."}, status_code=403)
    length = request.headers.get("content-length")
    if length and (not length.isdigit() or int(length) > 6 * 1024 * 1024):
        return JSONResponse({"detail": "Yêu cầu quá lớn."}, status_code=413)
    return None


def secure_headers(request, status, headers):
    path = request.url.path
    headers["X-Content-Type-Options"] = "nosniff"
    headers["X-Frame-Options"] = "DENY"
    headers["Referrer-Policy"] = "no-referrer"
    headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    if path.startswith("/api"):
        # Danh sách công khai kèm ETag thì trình duyệt được giữ và hỏi lại; còn lại không được lưu. Ảnh
        # riêng của người dùng cũng có ETag (FileResponse tự thêm) nên route phải tự đặt no-store.
        kept = "etag" in headers and headers.get("cache-control") != "no-store"
        headers["Cache-Control"] = "no-cache" if kept else "no-store"
        return
    if os.getenv('GOOGLE_CLIENT_ID', '').strip():
        headers['Referrer-Policy'] = (
            'no-referrer-when-downgrade' if request.url.hostname == 'localhost' and request.url.scheme == 'http'
            else 'strict-origin-when-cross-origin'
        )
        headers['Cross-Origin-Opener-Policy'] = 'same-origin-allow-popups'
    # Vite fingerprints these files; revised builds get different URLs.
    # Clinical images and HTML must still revalidate after updates.
    if status == 200 and re.search(r"^/assets/.*-[A-Za-z0-9_-]{8,}\.(?:js|css|woff2?)$", path):
        headers["Cache-Control"] = "public, max-age=31536000, immutable"
    elif status in (200, 304) and path.startswith("/assets/library/illustrations/"):
        # AI concept illustrations change rarely: reuse for a day, then revalidate in the background.
        headers["Cache-Control"] = "public, max-age=86400, stale-while-revalidate=604800"
    else:
        headers["Cache-Control"] = "no-cache"
    headers["Content-Security-Policy"] = (
        "default-src 'self'; img-src 'self' blob: data: https://*.googleusercontent.com; "
        "style-src 'self' 'unsafe-inline' https://accounts.google.com; "
        "script-src 'self' https://accounts.google.com/gsi/client; "
        "connect-src 'self' https://accounts.google.com; frame-src https://accounts.google.com; "
        "frame-ancestors 'none'; base-uri 'self'; form-action 'self'"
    )
