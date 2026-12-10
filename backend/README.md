# Derma: backend

FastAPI + SQLAlchemy. Cơ sở dữ liệu: SQL Server khi có `database.local.json` hoặc `DATABASE_URL`, nếu không thì SQLite tại `data/derma.db`.

## Lệnh (chạy trong thư mục `backend`)

```powershell
..\.venv\Scripts\python.exe -m uvicorn app.main:app --reload   # chạy API ở cổng 8000
..\.venv\Scripts\python.exe -m ruff check app                   # kiểm tra mã
..\.venv\Scripts\python.exe -m app.cli.create_admin            # tạo tài khoản quản trị
```

Thư viện cần cài nằm trong `requirements/`: `base.txt` (chạy), `sqlserver.txt` (thêm driver SQL Server), `image.txt` (PyTorch cho mô hình ảnh), `dev.txt` (công cụ kiểm tra mã).

## Cấu trúc

```
app/
  main.py         tạo ứng dụng, gắn router, phục vụ frontend/dist
  core/           cấu hình, bảo mật, middleware, schema
  database/       kết nối, model, migration
  data/           dữ liệu khởi tạo, bản dịch ICD
  modules/        auth, library (+ icd/), symptoms, assistant, images,
                  history, profile, admin; mỗi module có routes.py
  integrations/   gemini
  cli/            lệnh chạy tay
models/           mô hình ảnh: active/ đang dùng, archive/ bản cũ
```

Thêm nhóm API mới: tạo `app/modules/<tên>/routes.py` có `router = APIRouter()`, import nó trong `app/main.py` rồi thêm vào vòng `for module in (...)` gắn router.
