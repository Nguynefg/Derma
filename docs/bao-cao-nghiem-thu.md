# Báo cáo nghiệm thu dự án Derma

Phiên bản 3.1 · tháng 12/2026 · Repository: https://github.com/Nguynefg/Derma

## 1. Tóm tắt

Derma là website tra cứu thông tin bệnh lý bằng tiếng Việt, có dẫn nguồn. Người dùng tra theo tên bệnh, theo triệu chứng, hỏi trợ lý, hoặc tải ảnh da để mô hình gợi ý nhóm bệnh. Quản trị viên biên tập thư viện, quản lý tài khoản, tài liệu và duyệt ảnh. Hệ thống chỉ cung cấp thông tin tham khảo, không chẩn đoán và không thay thế bác sĩ.

Kết quả chính:

| Hạng mục | Kết quả |
|---|---|
| Thư viện | 141 bài đã xuất bản có nguồn, 7.982 mục phân loại ICD-11 tiếng Việt, 80 dấu hiệu, 370 nguồn tham khảo |
| Mô hình ảnh | ConvNeXt-Tiny v3.1, 23 nhóm bệnh da: top-1 71,6%; trả lời 58,4% số ảnh với độ đúng 90,9% |
| Kiểm thử | 147 test tự động (pytest) qua 100%, chạy trong CI mỗi lần push |
| Hiệu năng | Tìm kiếm 0,1–0,2 s; FCP trang chủ 152 ms (localhost); bundle chính 137 KB gzip |
| Bảo mật | pip-audit và npm audit: 0 lỗ hổng đã biết |
| Kế hoạch | 23/23 issue trên GitHub đã đóng, 5 sprint |

## 2. Phạm vi và yêu cầu

**Tác nhân:** Khách, Người dùng đã đăng nhập, Quản trị viên.

| Module | Chức năng | Trang |
|---|---|---|
| Thư viện bệnh lý | Tìm theo tên Việt/Anh, có hoặc không dấu; lọc chuyên khoa, nhóm, dấu hiệu; trang bài có "Dễ nhầm với" và nguồn | `/thu-vien` |
| Tra cứu triệu chứng | Chọn nhiều dấu hiệu, xếp bài theo mức trùng khớp | `/trieu-chung` |
| Kiểm tra ảnh | Tải và cắt ảnh, mô hình gợi ý 3 nhóm, từ chối khi không đủ tin cậy | `/hinh-anh` |
| Trợ lý | Trả lời bằng đoạn trích có nguồn; cảnh báo dấu hiệu cấp cứu; tra web khi được phép | `/tro-ly` |
| Tài khoản | Hồ sơ, bài đã lưu, lịch sử, ảnh riêng; đăng nhập Google | `/tai-khoan`, `/lich-su` |
| Quản trị | Biên tập bài, hàng ảnh chờ duyệt, bài nháp AI, tài khoản, tài liệu có phiên bản, nhật ký | `/quan-tri` |

## 3. Kiến trúc

```
Trình duyệt ── React 19 + TypeScript (Vite) ──► FastAPI (Python) ──► SQL Server / PostgreSQL / SQLite
                                                  │
                                                  ├─ Mô hình ảnh ConvNeXt-Tiny (PyTorch, chạy cục bộ)
                                                  └─ Gemini + Google Search (tùy chọn, khi người dùng cho phép)
```

- **Frontend** (`frontend/src`): `app/` (định tuyến, khung trang), `features/` (mỗi trang một thư mục), `shared/` (API, component, kiểu, CSS nền). Nạp lười từng trang.
- **Backend** (`backend/app`): `core/` (cấu hình, middleware bảo mật), `database/` (15 bảng, migration tự động), `modules/` (library, symptoms, images, assistant, auth, profile, history, admin), `integrations/gemini/`.
- **CSDL**: 15 bảng; sơ đồ trong `docs/database/`.
- **Nghiên cứu** (`research/`): chuẩn bị dữ liệu, huấn luyện, đánh giá, đóng gói mô hình.

## 4. Dữ liệu

- **Phân loại**: ICD-11 của WHO, dịch tiếng Việt; đã loại 7.317 mục không phải bệnh (có sao lưu).
- **Nội dung bài**: biên soạn từ MedlinePlus, NHS, DermNet; mỗi bài ghi nguồn.
- **Ảnh**: ảnh lâm sàng Wikimedia Commons (Public domain, CC0, CC BY, CC BY-SA) có ghi công tại trang Nguồn; tranh minh họa tự tạo.
- **Dữ liệu huấn luyện**: DermNet, 23 nhóm; từ 19.559 ảnh còn 17.826 ảnh sau khi loại trùng và nhãn mâu thuẫn; train 11.239 / validation 2.808 / test 3.779.

## 5. Mô hình ảnh

| Phiên bản | Kiến trúc | Top-1 | Macro-F1 | Ảnh được trả lời | Đúng trong số đã trả lời |
|---|---|---|---|---|---|
| v1 | ResNet-18 khóa mạng | 34,6% | 0,318 | 28,0% | 64,2% |
| v2 | ResNet-18 học toàn bộ | 61,4% | 0,591 | 26,7% | 92,4% |
| v3 | ConvNeXt-Tiny, EMA | 71,2% | 0,682 | 39,1% | 95,3% |
| **v3.1** | v3 + TTA + ngưỡng mới | **71,6%** | **0,688** | **58,4%** | **90,9%** |

Ngưỡng chọn trên validation; tập test chỉ đọc một lần. Gói mô hình có mã băm SHA-256 cho trọng số, dữ liệu và báo cáo đánh giá.

## 6. Kiểm thử

- **Tự động:** 147 test pytest (`backend/tests`), chạy trên SQLite và thư mục ảnh tạm; Gemini và mô hình được thay bằng bản giả. Phủ: tra cứu, triệu chứng, đăng nhập, CSRF, phân quyền, ảnh, hàng chờ duyệt, bài nháp AI, trợ lý, cảnh báo cấp cứu, bộ nhớ đệm tìm kiếm, lỗi 500. Mã lỗi được kiểm tra: 400, 401, 403, 404, 413, 422, 429, 500, 502, 503.
- **CI (GitHub Actions):** Ruff, pytest, pip-audit; frontend: npm audit, kiểm tra kiểu và build.
- **Thủ công (11/12/2026):** duyệt ảnh, xóa ảnh, "Xóa tất cả" trên trang quản trị; cài đặt từ bản clone sạch bằng `start.cmd`; diễn tập kịch bản demo (tìm kiếm, triệu chứng, trợ lý, cảnh báo cấp cứu); phân tích ảnh bằng Gemini thật. Chạy 16 bước trên trình duyệt thật bằng Playwright (tìm kiếm, đọc bài, triệu chứng, trợ lý, tải ảnh có và không cho phép Gemini, đăng ký, lưu bài, chặn trang quản trị, độ rộng 390–1280 px): 16/16 đạt.

## 7. Bảo mật

Mật khẩu băm scrypt; phiên cookie HttpOnly hết hạn sau 12 giờ; token CSRF; chặn origin lạ; giới hạn thân yêu cầu 6 MB và ảnh 5 MB / 12 triệu điểm ảnh; header bảo mật (nosniff, X-Frame-Options, Referrer-Policy, CSP); ảnh chỉ gửi tới Gemini khi người dùng tích ô cho phép, mặc định tắt; giới hạn tần suất theo IP; khóa API chỉ ở máy chủ; lỗi 500 không lộ chi tiết; ảnh người dùng gửi duyệt tự xóa sau 30 ngày.

## 8. Hiệu năng

| Chỉ số | Kết quả |
|---|---|
| FCP trang chủ / Thư viện (localhost) | 152 ms / 64 ms |
| Tìm kiếm thư viện | 0,1–0,2 s; lượt đầu sau khởi động 0,2 s (chỉ mục dựng sẵn) |
| Bundle JavaScript chính | 137 KB sau gzip; 9 trang nạp lười |

## 9. Giới hạn

- Mô hình ảnh chưa được thẩm định lâm sàng; chỉ để tham khảo.
- Dữ liệu DermNet không có mã người bệnh, nên chưa loại được ảnh của cùng một người nằm ở hai tập.
- Nhận diện bằng Gemini phụ thuộc dịch vụ bên ngoài (có thể quá tải hoặc giới hạn lượt).
- Cấu hình Docker (`Dockerfile`, `compose.yaml`) chưa được chạy thử và nằm ngoài phạm vi nghiệm thu; ảnh Docker không kèm PyTorch và mô hình ảnh.
- FCP đo trên localhost, chưa giả lập mạng chậm.

## 10. Hướng phát triển

- Thẩm định mô hình với bác sĩ da liễu; bổ sung dữ liệu có mã người bệnh.
- Mở rộng số bài biên soạn ngoài da liễu.
- Thêm ảnh Docker có mô hình ảnh; triển khai HTTPS.

## Phụ lục

- Hướng dẫn cài đặt: `README.md`
- Kịch bản demo: `docs/demo.md`
- Slide thuyết trình: `docs/slide-derma.pptx`
- Mô hình: `backend/models/README.md` · Huấn luyện: `research/README.md` · CSDL: `docs/database/`
