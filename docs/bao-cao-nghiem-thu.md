# Báo cáo nghiệm thu dự án Derma

Mô hình ảnh v6+v7 · tháng 12/2026 · Repository: https://github.com/Nguynefg/Derma

## 1. Tóm tắt

Derma là website tra cứu thông tin bệnh lý bằng tiếng Việt, có dẫn nguồn. Người dùng tra theo tên bệnh, theo triệu chứng, hỏi trợ lý, hoặc tải ảnh da để mô hình gợi ý nhóm bệnh. Quản trị viên biên tập thư viện, quản lý tài khoản, tài liệu và duyệt ảnh. Hệ thống chỉ cung cấp thông tin tham khảo, không chẩn đoán và không thay thế bác sĩ.

Kết quả chính:

| Hạng mục | Kết quả |
|---|---|
| Thư viện | 140 bài đã xuất bản có nguồn, 7.982 mục phân loại ICD-11 tiếng Việt, 80 dấu hiệu, 370 nguồn tham khảo |
| Mô hình ảnh | v6+v7 (hai mạng ConvNeXt đoán chung), 23 nhóm bệnh da và da bình thường. Trên 7.436 ảnh test nhiều nguồn: top-1 57,7%, top-3 80,4%; thấy chắc ở 21,2% số ảnh, đúng 93,7% trong số đó |
| Kiểm thử | 211 test tự động (pytest) qua 100%, chạy trong CI mỗi lần push |
| Hiệu năng | Tìm kiếm 0,1–0,2 s; FCP trang chủ 152 ms (localhost); bundle chính 137 KB gzip |
| Bảo mật | npm audit: 0 lỗ hổng đã biết. pip-audit: còn 1 lỗ hổng của Pillow (CVE-2026-137940, chưa có bản vá); Derma không dùng hàm bị lỗi nên không bị ảnh hưởng, CI bỏ qua riêng mã này |
| Kế hoạch | 23/23 issue trên GitHub đã đóng, 5 sprint |

## 2. Phạm vi và yêu cầu

**Tác nhân:** Khách, Người dùng đã đăng nhập, Quản trị viên.

| Module | Chức năng | Trang |
|---|---|---|
| Thư viện bệnh lý | Tìm theo tên Việt/Anh, có hoặc không dấu; lọc chuyên khoa, nhóm, dấu hiệu; trang bài có "Dễ nhầm với" và nguồn | `/thu-vien` |
| Tra cứu triệu chứng | Chọn nhiều dấu hiệu, xếp bài theo mức trùng khớp | `/trieu-chung` |
| Kiểm tra ảnh | Tải và cắt ảnh, mô hình gợi ý 3 nhóm, nói rõ khi chưa chắc, nhắc đi khám khi có dấu hiệu nghi ung thư da | `/hinh-anh` |
| Trợ lý | Trả lời bằng đoạn trích có nguồn; cảnh báo dấu hiệu cấp cứu; tra web khi được phép | `/tro-ly` |
| Tài khoản | Hồ sơ, bài đã lưu, lịch sử, ảnh riêng; đăng nhập Google | `/tai-khoan`, `/lich-su` |
| Quản trị | Biên tập bài, hàng ảnh chờ duyệt, bài nháp AI, tài khoản, tài liệu có phiên bản, nhật ký | `/quan-tri` |

## 3. Kiến trúc

```
Trình duyệt ── React 19 + TypeScript (Vite) ──► FastAPI (Python) ──► SQL Server / PostgreSQL / SQLite
                                                  │
                                                  ├─ Mô hình ảnh v6+v7: ConvNeXt-Small và ConvNeXt-Base (PyTorch, chạy cục bộ)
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
- **Dữ liệu huấn luyện v6+v7**: 50.650 ảnh gộp từ DermNet, SCIN, Fitzpatrick17k, ISIC, DermaCon-IN, SkinDisNet và vài bộ nhỏ; train 32.939 / validation 7.263 / test 10.448. Ảnh trùng và ảnh gần giống nhau được gom nhóm rồi mới chia tập.
- **Dữ liệu của v1–v3.1**: chỉ DermNet, 23 nhóm; từ 19.559 ảnh còn 17.826 ảnh sau khi loại trùng và nhãn mâu thuẫn; train 11.239 / validation 2.808 / test 3.779.

## 5. Mô hình ảnh

### Bản đang dùng, so với bản cũ trên cùng 7.436 ảnh test

| Chỉ số | v3.1 (cũ) | **v6+v7 (đang dùng)** |
|---|---|---|
| Đúng ngay gợi ý đầu (top-1) | 26,2% | **57,7%** |
| Đúng trong 3 gợi ý (top-3) | 44,3% | **80,4%** |
| Riêng ảnh người dùng tự chụp (top-1 / top-3) | 14,3% / 30,8% | **38,7% / 71,6%** |
| Ảnh mô hình thấy chắc / đúng trong số đó | 18,0% / 58,7% | **21,2% / 93,7%** |

So sánh dùng 7.436 trong 10.448 ảnh test: đã bỏ các ảnh DermNet mà bản cũ từng học hoặc gần giống ảnh từng học, để không bản nào được lợi. Macro-F1 của v6+v7 là 0,539. Lời nhắc đi khám bắt được 91,4% ảnh ung thư và tiền ung thư da, nhắc nhầm 9,3% ảnh bệnh khác.

### Các bản cũ, chấm trên 3.779 ảnh test DermNet

| Phiên bản | Kiến trúc | Top-1 | Macro-F1 | Ảnh được trả lời | Đúng trong số đã trả lời |
|---|---|---|---|---|---|
| v1 | ResNet-18 khóa mạng | 34,6% | 0,318 | 28,0% | 64,2% |
| v2 | ResNet-18 học toàn bộ | 61,4% | 0,591 | 26,7% | 92,4% |
| v3 | ConvNeXt-Tiny, EMA | 71,2% | 0,682 | 39,1% | 95,3% |
| v3.1 | v3 + TTA + ngưỡng mới | 71,6% | 0,688 | 58,4% | 90,9% |

**Vì sao 71,6% của v3.1 cao hơn 57,7% của v6+v7?** Hai con số đo trên hai bộ ảnh khác nhau. Bộ DermNet cũ chỉ có một nguồn, và nhiều ảnh gần giống nhau nằm ở cả tập huấn luyện lẫn tập test nên điểm bị cao hơn thực tế. Bộ mới gồm nhiều nguồn, có ảnh người dùng tự chụp, và đã tách các ảnh gần giống nhau về cùng một tập. Trên cùng bộ mới, v3.1 chỉ đạt 26,2%.

Ngưỡng luôn chọn trên validation. Tập test mới đã đọc hai lần: một lần cho v6, một lần cho v7. Gói mô hình có mã băm SHA-256 cho trọng số, dữ liệu và báo cáo đánh giá.

## 6. Kiểm thử

- **Tự động:** 211 test pytest (`backend/tests`), chạy trên SQLite và thư mục ảnh tạm; Gemini và mô hình được thay bằng bản giả. Phủ: tra cứu, triệu chứng, đăng nhập, CSRF, phân quyền, ảnh, hàng chờ duyệt, bài nháp AI, trợ lý, cảnh báo cấp cứu, bộ nhớ đệm tìm kiếm, lỗi 500. Mã lỗi được kiểm tra: 400, 401, 403, 404, 413, 422, 429, 500, 502, 503.
- **CI (GitHub Actions):** Ruff, pytest, pip-audit; frontend: npm audit, ESLint, kiểm tra kiểu và build.
- **Thủ công (11/12/2026):** duyệt ảnh, xóa ảnh, "Xóa tất cả" trên trang quản trị; cài đặt từ bản clone sạch bằng `start.cmd`; diễn tập kịch bản demo (tìm kiếm, triệu chứng, trợ lý, cảnh báo cấp cứu); phân tích ảnh bằng Gemini thật. Chạy 16 bước trên trình duyệt thật bằng Playwright (tìm kiếm, đọc bài, triệu chứng, trợ lý, tải ảnh có và không cho phép Gemini, đăng ký, lưu bài, chặn trang quản trị, độ rộng 390–1280 px): 16/16 đạt; chạy lại ngày 24/12/2026 với mô hình v6+v7, 16/16 đạt.

## 7. Bảo mật

Mật khẩu băm scrypt; phiên cookie HttpOnly hết hạn sau 12 giờ; token CSRF; chặn origin lạ; giới hạn thân yêu cầu 6 MB và ảnh 5 MB / 12 triệu điểm ảnh; header bảo mật (nosniff, X-Frame-Options, Referrer-Policy, CSP); ảnh chỉ gửi tới Gemini khi người dùng bấm nút đồng ý; giới hạn tần suất theo IP; khóa API chỉ ở máy chủ; lỗi 500 không lộ chi tiết; ảnh người dùng gửi duyệt tự xóa sau 30 ngày.

## 8. Hiệu năng

| Chỉ số | Kết quả |
|---|---|
| FCP trang chủ / Thư viện (localhost) | 152 ms / 64 ms |
| Tìm kiếm thư viện | 0,1–0,2 s; lượt đầu sau khởi động 0,2 s (chỉ mục dựng sẵn) |
| Bundle JavaScript chính | 137 KB sau gzip; 9 trang nạp lười |

## 9. Giới hạn

- Mô hình ảnh chưa được thẩm định lâm sàng; chỉ để tham khảo.
- Mô hình yếu với ảnh người dùng tự chụp: đúng ngay gợi ý đầu 38,7%, và lời nhắc đi khám chỉ bắt được 2/14 ảnh ung thư loại này. Không có lời nhắc không có nghĩa là lành tính.
- Phần lớn nguồn ảnh không có mã người bệnh, nên có thể còn ảnh của cùng một người nằm ở hai tập.
- Nhận diện bằng Gemini phụ thuộc dịch vụ bên ngoài (có thể quá tải hoặc giới hạn lượt).
- Cấu hình Docker (`Dockerfile`, `compose.yaml`) đã chạy thử với PostgreSQL ngày 25/12/2026 (tra cứu, tài khoản, lưu ảnh, khởi động lại vẫn giữ dữ liệu), nhưng không kèm PyTorch, mô hình ảnh và dữ liệu ICD.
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
