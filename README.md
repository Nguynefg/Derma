# Derma

Website tra cứu thông tin bệnh lý bằng tiếng Việt: thư viện bài viết, tra theo triệu chứng, trợ lý hỏi đáp và kiểm tra ảnh da bằng mô hình chạy trên máy chủ.

> Derma chỉ cung cấp thông tin tham khảo. Kết quả tra cứu, câu trả lời của trợ lý và nhóm bệnh do mô hình ảnh gợi ý không thay thế việc khám và chẩn đoán của bác sĩ.

## Chức năng

| Trang | Đường dẫn | Nội dung |
|---|---|---|
| Trang chủ | `/` | Bài nổi bật, danh mục chuyên khoa, lối vào nhanh các chức năng |
| Thư viện | `/thu-vien` | Tìm theo tên Việt/Anh hoặc từ khóa; lọc theo chuyên khoa, nhóm, dấu hiệu. Trang bài gồm tổng quan, yếu tố nguy cơ, phòng ngừa, khi nào cần đi khám, chăm sóc, "Dễ nhầm với" và nguồn tham khảo. Bài bệnh da có ảnh lâm sàng thật (Wikimedia, có ghi công) |
| Mục ICD | `/thu-vien/muc/{id}` | Mục phân loại ICD-11 đã dịch sang tiếng Việt |
| Triệu chứng | `/trieu-chung` | Chọn một hoặc nhiều dấu hiệu để tìm bài liên quan |
| Kiểm tra ảnh | `/hinh-anh` | Tải ảnh da, mô hình gợi ý 3 nhóm bệnh có điểm cao nhất kèm bài viết liên quan |
| Trợ lý | `/tro-ly` | Hỏi đáp dựa trên thư viện; khi thư viện chưa có thì tra web qua Gemini (nếu được cấu hình) và hiện nguồn riêng. Nhận biết câu hỏi có dấu hiệu cấp cứu và nhắc đi khám ngay |
| Nguồn | `/nguon` | Nguồn dữ liệu và ghi công ảnh |
| Tài khoản | | Hồ sơ, bài đã lưu, lịch sử tra cứu, ảnh riêng |
| Quản trị | `/quan-tri` | Biên tập và xuất bản bài, phần hướng dẫn, tài liệu, tài khoản, nhật ký thao tác; duyệt ảnh gửi lên thành ảnh mẫu |

Khách dùng được mọi chức năng tra cứu mà không cần tài khoản. Chỉ cần đăng nhập khi lưu bài, lịch sử hoặc ảnh riêng. Đăng nhập Google bật khi có `GOOGLE_CLIENT_ID`.

### Hàng ảnh chờ duyệt

Ảnh người dùng kiểm tra có thể được gửi về hàng chờ của admin (không gắn với tài khoản, tự xóa sau 30 ngày nếu chưa duyệt, tối đa 500 ảnh). Khi Gemini nhận ra bệnh, ảnh được gắn sẵn nhãn gợi ý. Nếu bệnh chưa có trong thư viện, hệ thống tạo chủ đề mới ở trạng thái chưa xuất bản và tự viết một bài nháp kèm nguồn để admin duyệt. Admin duyệt ảnh thành **ảnh mẫu**, từ chối hoặc xóa (từng ảnh hoặc cả danh sách).

## Mô hình ảnh

Web đang dùng **v6+v7**: hai mạng ConvNeXt (Small và Base) đoán chung, phân ảnh vào 23 nhóm bệnh da và một nhóm da bình thường, huấn luyện bằng PyTorch trên 50.650 ảnh từ nhiều nguồn. Web luôn hiện **3 nhóm để tham khảo**, không kết luận một bệnh; nhắc đi khám khi ảnh có nét giống tổn thương tiền ung thư hoặc ung thư da; điểm quá thấp thì không nêu tên nhóm nào.

| Cùng 7.436 ảnh test nhiều nguồn | v3.1 (bản cũ) | **v6+v7 (đang dùng)** |
|---|---|---|
| Nhóm đúng đứng đầu | 26,2% | **57,7%** |
| Nhóm đúng nằm trong 3 gợi ý | 44,3% | **80,4%** |
| Riêng ảnh người dùng tự chụp (đứng đầu / trong 3 gợi ý) | 14,3% / 30,8% | **38,7% / 71,6%** |
| Ảnh mô hình thấy chắc / đúng trong số đó | 18,0% / 58,7% | **21,2% / 93,7%** |

v3.1 chỉ học ảnh DermNet nên kém trên các nguồn ảnh khác. Lời nhắc đi khám chỉ bắt được 2/14 ảnh ung thư do người dùng tự chụp: không có lời nhắc **không** có nghĩa là lành tính.

Các bản cũ, chấm trên tập test DermNet riêng (3.779 ảnh, không so thẳng được với bảng trên):

| Phiên bản | Kiến trúc | Đúng nhóm (top-1) | Ảnh được trả lời | Đúng trong số đã trả lời |
|---|---|---|---|---|
| v1 | ResNet-18, chỉ học lớp cuối | 34,6% | 28,0% | 64,2% |
| v2 | ResNet-18, học toàn bộ | 61,4% | 26,7% | 92,4% |
| v3 | ConvNeXt-Tiny, EMA | 71,2% | 39,1% | 95,3% |
| v3.1 (lưu trữ) | Trọng số v3 + chấm 4 góc nhìn (TTA) + ngưỡng mới | 71,6% | 58,4% | 90,9% |

Chi tiết chỉ số và cách đổi mô hình: [backend/models/README.md](backend/models/README.md). Huấn luyện lại: [research/README.md](research/README.md). Mô hình chưa được thẩm định lâm sàng.

## Dữ liệu

- **Bài viết**: biên soạn từ các nguồn y khoa công khai (MedlinePlus, NHS, DermNet…), mỗi bài ghi nguồn tham khảo.
- **Phân loại**: nhập từ [ICD-11 của WHO](https://icd.who.int/), dịch và chuẩn hóa sang tiếng Việt. Chỉ giữ các mục là bệnh; mục hành chính, thủ thuật… đã được lọc bỏ.
- **Ảnh**: ảnh lâm sàng từ Wikimedia Commons (Public domain, CC0, CC BY, CC BY-SA), tranh minh họa tự tạo. Tác giả và giấy phép từng ảnh ở trang **Nguồn**.

## Công nghệ

| Thành phần | Công nghệ |
|---|---|
| Giao diện | React 19, TypeScript, Vite, CSS thuần |
| Backend | Python, FastAPI, Uvicorn, SQLAlchemy |
| Cơ sở dữ liệu | Microsoft SQL Server (pyodbc); SQLite để thử nhanh; PostgreSQL khi chạy Docker |
| Mô hình ảnh | PyTorch, Torchvision (ConvNeXt-Tiny), Pillow |
| AI bên ngoài (tùy chọn) | Google Gemini, có tra cứu Google Search |
| Kiểm tra mã | Ruff (Python), ESLint, Prettier, TypeScript |

## Cấu trúc thư mục

```
derma/
├── frontend/   Giao diện React
│   ├── src/app/        Khung ứng dụng: định tuyến, header, footer, thanh tab mobile
│   ├── src/features/   Mỗi thư mục một trang (home, library, symptoms, images, assistant, admin…)
│   ├── src/shared/     Dùng chung: gọi API, component, kiểu dữ liệu, tiện ích, CSS dùng chung
│   └── public/assets/  Logo, ảnh lâm sàng, tranh minh họa
├── backend/    API FastAPI
│   ├── app/core/       Cấu hình, middleware bảo mật, schema chung
│   ├── app/database/   Kết nối, bảng dữ liệu, migration
│   ├── app/modules/    Chức năng: library, images, assistant, symptoms, auth, profile, history, admin
│   ├── app/integrations/gemini/  Gọi Gemini
│   ├── app/data/       Nội dung có sẵn: bài gốc, hướng dẫn, tên ICD tiếng Việt
│   ├── models/         Mô hình ảnh (active/ đang dùng, archive/ bản cũ)
│   └── data/images/    Ảnh người dùng và ảnh chờ duyệt
├── research/   Huấn luyện, đánh giá và đóng gói mô hình ảnh
├── scripts/    Công cụ chạy tay: khởi động, nhập ICD, tìm ảnh, huấn luyện, bảo trì (*.cmd)
├── docs/       Báo cáo nghiệm thu, slide, kịch bản demo, sơ đồ ERD và schema
├── storage/    Sao lưu, báo cáo, file tạm (không lên git)
├── start.cmd   Khởi động web trên Windows
└── compose.yaml  Chạy bằng Docker
```

## Chạy trên Windows

**Cần có:** Python 3.11+, Node.js 22+. Dùng SQL Server thì cần thêm SQL Server và ODBC Driver 17/18.

1. **Cơ sở dữ liệu.** Sao chép `backend/database.sqlserver.example.json` thành `backend/database.local.json` rồi sửa tên máy chủ, tên CSDL (mặc định `BenhLy`) và cách đăng nhập. Không có file này và không đặt `DATABASE_URL` thì backend dùng SQLite tại `backend/data/derma.db`.
2. **Biến môi trường.** Tạo file `.env` ở thư mục gốc nếu cần (xem bảng bên dưới). Không có `.env` web vẫn chạy, chỉ không có phần Gemini và đăng nhập Google.
3. **Khởi động.** Mở thư mục gốc dự án và chạy:

   ```powershell
   .\start.cmd
   ```

   Lần đầu script tự tạo `.venv`, cài thư viện Python (thêm PyTorch nếu có `backend/models/active/model-card.json`), cài và build giao diện. Sau đó mở [http://127.0.0.1:8000](http://127.0.0.1:8000). Giữ cửa sổ mở khi dùng; `Ctrl + C` để dừng. Cổng 8000 đang bận thì chạy `set DERMA_PORT=8001` trước `start.cmd`.

4. **Tài khoản quản trị** (chạy trong thư mục `backend`):

   ```powershell
   ..\.venv\Scripts\python.exe -m app.cli.create_admin
   ```

Sửa giao diện chỉ cần build lại (`npm run build` trong `frontend`) rồi tải lại trang. Sửa backend thì phải chạy lại `start.cmd`.

### Biến môi trường

| Biến | Ý nghĩa |
|---|---|
| `GEMINI_API_KEY` | Khóa Gemini. Để trống thì trợ lý chỉ trả lời từ thư viện và không tự nhận diện bệnh trên ảnh |
| `GEMINI_MODEL`, `GEMINI_CHAT_MODEL`, `GEMINI_IMAGE_MODEL` | Đổi model Gemini dùng cho từng việc (tùy chọn) |
| `GOOGLE_CLIENT_ID` | Bật đăng nhập Google |
| `ALLOWED_ORIGINS` | Các địa chỉ được gọi API, cách nhau bằng dấu phẩy |
| `COOKIE_SECURE` | `true` khi chạy qua HTTPS |
| `DATABASE_URL` | Chuỗi kết nối SQLAlchemy, thay cho `database.local.json` |
| `DERMA_SQL_PASSWORD` | Mật khẩu SQL Server khi đăng nhập bằng tài khoản SQL |
| `DERMA_IMAGE_STORAGE` | Thư mục lưu ảnh (mặc định `backend/data/images`) |
| `DERMA_IMAGE_MODEL_CARD` | Đường dẫn thẻ mô hình; `off` để tắt mô hình ảnh |
| `POSTGRES_PASSWORD` | Mật khẩu PostgreSQL khi chạy Docker |

Không đưa `.env`, `database.local.json`, ảnh người dùng, dữ liệu huấn luyện hay trọng số mô hình lên git.

## Chạy bằng Docker

> Bản Docker có đủ 140 bài viết nhưng **không kèm mô hình ảnh cục bộ** (chưa cài PyTorch) và chưa có dữ liệu ICD. Phân tích ảnh dùng được qua Gemini nếu có `GEMINI_API_KEY` trong `.env`.

`compose.yaml` dùng PostgreSQL thay cho SQL Server. Đặt `POSTGRES_PASSWORD` trong `.env`, rồi:

```bash
docker compose up --build
```

## Phát triển

Giao diện (trong `frontend`):

```powershell
npm run dev            # máy chủ phát triển Vite
npm run lint           # ESLint
npm run format:check   # Prettier
npm run build          # kiểm tra kiểu + build vào dist/
```

Backend (ở thư mục gốc):

```powershell
.\.venv\Scripts\python.exe -m pip install -r backend\requirements\dev.txt
.\.venv\Scripts\python.exe -m ruff check backend\app backend\tests
.\.venv\Scripts\python.exe -m pytest backend\tests -q
```

Bộ test (`backend/tests`) chạy trên CSDL SQLite và thư mục ảnh tạm riêng, không đụng tới SQL Server hay ảnh thật; Gemini và mô hình ảnh được thay bằng bản giả. GitHub Actions chạy Ruff, pytest và build giao diện mỗi lần push hoặc mở pull request vào `main`.

## Tài liệu

- [Báo cáo nghiệm thu](docs/bao-cao-nghiem-thu.md) · [Slide thuyết trình](docs/slide-derma.pptx) · [Kịch bản demo](docs/demo.md)
- [Sơ đồ cơ sở dữ liệu (ERD)](docs/database/erd-tong-the.md)
- [Schema SQL Server](docs/database/schema-sqlserver.sql)
- [Mô hình ảnh](backend/models/README.md)
- [Huấn luyện mô hình](research/README.md)
