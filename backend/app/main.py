"""Application entry point: startup, middleware, routers and frontend hosting."""

import os
import logging
import mimetypes
from contextlib import asynccontextmanager
import re
import threading
from pathlib import Path
from dotenv import load_dotenv
from app.modules.images.image_model import warm_up_image_model
from app.core.paths import PROJECT_ROOT

load_dotenv(PROJECT_ROOT / '.env', override=False)
from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.exceptions import RequestValidationError
from fastapi.staticfiles import StaticFiles
from PIL import Image
from app.database.connection import Base, engine
from app.core.responses import PublicJSONResponse
from app.database.migrations.numeric_ids import upgrade
from app.database.migrations.indexes import ensure_indexes
from app.database.migrations.image_review_uploads import ensure_nullable_image_owner
from app.data.seed import seed
from app.data.library_expansion import seed_expansion
from app.data.library_extended import seed_extended
from app.data.library_dermnet import seed_dermnet
from app.data.library_general import seed_general
from app.modules.library.icd.importer import process_pending_import
from app.modules.library.icd.merge import merge_icd_tables
from app.modules.library.icd.chapters import translate_chapter_titles
from app.modules.library.icd.translation import apply_translated_titles
from app.modules.library.icd.visibility import sync_hidden_markers
from app.modules.library.documents import seed_documents
from app.core.middleware import BoundedBody, PublicCompression, Safeguards
import app.modules.auth.routes as auth
import app.modules.auth.google as google_auth
import app.modules.library.routes as library
import app.modules.history.routes as history
import app.modules.images.routes as images
import app.modules.assistant.routes as knowledge
import app.modules.admin.routes as admin
import app.modules.library.icd.routes as icd
import app.modules.symptoms.routes as symptoms
import app.modules.profile.routes as profile

Image.MAX_IMAGE_PIXELS = 12_000_000


def quiet_client_disconnects():
    """Windows: trình duyệt đóng kết nối giữa chừng (tải lại, rời trang) làm asyncio in một
    ConnectionResetError vô hại. Bỏ qua riêng lỗi đó; mọi lỗi khác vẫn được ghi như cũ."""
    import asyncio
    import sys

    if sys.platform != "win32":
        return
    loop = asyncio.get_running_loop()
    previous = loop.get_exception_handler()

    def handler(loop, context):
        if isinstance(context.get("exception"), ConnectionResetError):
            return
        if previous:
            previous(loop, context)
        else:
            loop.default_exception_handler(context)

    loop.set_exception_handler(handler)


@asynccontextmanager
async def lifespan(_):
    quiet_client_disconnects()
    result = upgrade(engine, PROJECT_ROOT / 'storage/backups', apply=True)
    logging.getLogger("uvicorn.error").info(
        "Database schema v2: %s; provider=%s; expected tables=%d",
        result["status"],
        engine.dialect.name,
        len(Base.metadata.tables),
    )
    if result.get("backup"):
        logging.getLogger("uvicorn.error").info("Database backup: %s", result["backup"])
    logging.getLogger("uvicorn.error").info("Database indexes created: %s", ensure_indexes(engine) or "none missing")
    logging.getLogger("uvicorn.error").info(
        "Image review uploads: %s", ensure_nullable_image_owner(engine)
    )
    from app.database.connection import SessionLocal
    from app.modules.images.image_store import purge_stale_review_images

    with SessionLocal() as db:
        logging.getLogger("uvicorn.error").info(
            "Stale review images removed: %s", purge_stale_review_images(db)
        )
    seed()
    seed_documents()
    seed_expansion()
    seed_extended()
    seed_dermnet()
    seed_general()
    if engine.dialect.name == "mssql":
        merged_icd = merge_icd_tables(
            engine, PROJECT_ROOT / 'storage/backups'
        )
        if merged_icd["status"] == "merged":
            logging.getLogger("uvicorn.error").info("ICD consolidation: %s", merged_icd)
    pending_icd = (
        process_pending_import(engine, PROJECT_ROOT / 'storage/imports/icd-import')
        if engine.dialect.name == "mssql"
        else None
    )
    if pending_icd:
        logging.getLogger("uvicorn.error").info("ICD import: %s", pending_icd)
    translated = translate_chapter_titles(engine)
    if translated["updated_chapters"]:
        logging.getLogger("uvicorn.error").info("ICD Vietnamese chapter titles: %s", translated)
    translated_titles = apply_translated_titles(engine)
    if translated_titles["updated_titles"]:
        logging.getLogger("uvicorn.error").info("ICD Vietnamese titles: %s", translated_titles)
    logging.getLogger("uvicorn.error").info("Hidden non-disease ICD entries: %s", sync_hidden_markers(engine))
    from app.modules.library.guides import load_overrides

    with SessionLocal() as db:
        edited = load_overrides(db)
    if edited:
        logging.getLogger("uvicorn.error").info("Edited article guides: %s", edited)
    # Dựng sẵn chỉ mục tìm kiếm (~3 s trên SQL Server) ở luồng nền cho lượt tìm đầu tiên.
    from app.modules.library.search_index import warm_up

    warm_up(engine)
    # Nạp sẵn mô hình ảnh ở luồng nền để lượt phân tích đầu tiên không phải chờ vài giây.
    threading.Thread(target=warm_up_image_model, name="image-model-warmup", daemon=True).start()
    yield


# Windows thiếu kiểu MIME của WebP/AVIF trong registry: không khai báo thì ảnh bị trả về
# dạng application/octet-stream.
mimetypes.add_type("image/webp", ".webp")
mimetypes.add_type("image/avif", ".avif")

app = FastAPI(
    title="Derma Library API",
    version="0.2.0",
    lifespan=lifespan,
    default_response_class=PublicJSONResponse,
)
@app.exception_handler(RequestValidationError)
async def invalid_request(_request, error):
    # Never reflect password fields, patient text or validator context in errors.
    return JSONResponse(status_code=422, content={"detail": [
        {"loc": item.get("loc", []), "type": item.get("type", "validation_error"),
         "msg": "Thông tin chưa hợp lệ. Vui lòng kiểm tra lại."}
        for item in error.errors()
    ]})


app.add_middleware(BoundedBody)
app.add_middleware(PublicCompression)
app.add_middleware(Safeguards)
for module in (auth, google_auth, profile, library, symptoms, history, images, knowledge, admin, icd):
    app.include_router(module.router)


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "version": "0.2.0"}


# Serve the production React build from the same origin as the API.
FRONTEND = Path(
    os.getenv("FRONTEND_DIST", str(PROJECT_ROOT / "frontend" / "dist"))
)
if (FRONTEND / "assets").exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND / "assets"), name="assets")


@app.get("/")
def index():
    if not (FRONTEND / "index.html").exists():
        raise HTTPException(503, "Frontend chưa build. Chạy npm run build trong thư mục frontend.")
    return FileResponse(FRONTEND / "index.html")


# Đường dẫn của các trang giao diện (khớp frontend/src/app/routes.ts).
# Trả index.html để F5 hoặc mở link trực tiếp không bị 404; đường dẫn khác vẫn 404.
FRONTEND_ROUTES = {
    "thu-vien", "tro-ly", "trieu-chung", "hinh-anh", "lich-su", "nguon", "tai-khoan", "quan-tri",
}


@app.get("/{route}", include_in_schema=False)
def frontend_page(route: str):
    if route.strip("/") not in FRONTEND_ROUTES:
        # Vẫn trả mã 404, nhưng kèm giao diện để người dùng thấy thông báo và quay về trang chủ
        # thay vì một dòng JSON.
        if not (FRONTEND / "index.html").exists():
            raise HTTPException(404, "Không tìm thấy trang.")
        return FileResponse(FRONTEND / "index.html", status_code=404)
    return index()


# Trang con của Thư viện: /thu-vien/<tên-bài> và /thu-vien/muc/<mã> (xem frontend/src/app/routes.ts).
ARTICLE_PATH = re.compile(r"(?:muc/)?[\w-]{1,80}")


@app.get("/thu-vien/{rest:path}", include_in_schema=False)
def library_article_page(rest: str):
    if not ARTICLE_PATH.fullmatch(rest.strip("/")):
        return frontend_page("__unknown__")
    return index()
