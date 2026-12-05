# Kế hoạch 5 Sprint

| Sprint | Mục tiêu | Công việc chính | Kết quả bàn giao |
|---|---|---|---|
| 1 | Khảo sát và thiết kế | Thu thập yêu cầu, xác định tác nhân và use case, thiết kế kiến trúc, phác thảo giao diện | [requirements.md](requirements.md), [interface-layout.md](interface-layout.md) |
| 2 | Cơ sở dữ liệu và thư viện | Thiết kế ERD, nhập và dịch ICD-11, xây dựng API tìm kiếm và trang thư viện | [ERD](database/erd-tong-the.md), `schema-sqlserver.sql`, trang Thư viện |
| 3 | Triệu chứng, tài khoản, quản trị | Tra cứu triệu chứng, đăng ký và đăng nhập (kể cả Google), lưu bài, lịch sử, trang quản trị và nhật ký | Các trang Triệu chứng, Tài khoản, Quản trị; [google-sign-in.md](google-sign-in.md) |
| 4 | Ảnh và hỏi đáp | Chuẩn bị dữ liệu, huấn luyện và đóng gói ResNet-18; hỏi đáp BM25; nhánh AI bên ngoài | `research/`, trang Kiểm tra hình ảnh, Trợ lý AI; [hybrid-ai.md](hybrid-ai.md) |
| 5 | Kiểm thử và hoàn thiện | Kiểm thử tự động backend, CI, kiểm tra giao diện, sửa lỗi, tối ưu, hoàn thiện tài liệu | `backend/tests`, GitHub Actions, README |

## Việc còn mở

- [ ] Đối chiếu schema trực tiếp trên SQL Server với `models.py`.
- [ ] Đo hiệu năng tìm kiếm trên SQL Server với toàn bộ dữ liệu ICD.
- [ ] Bật bảo vệ nhánh `main` trên GitHub, yêu cầu CI thành công trước khi merge.
- [x] Thêm định tuyến URL cho giao diện (F5, nút Back, chia sẻ liên kết bài viết).
- [x] Trợ lý: bỏ đoạn trích lạc đề; nhận câu hỏi chỉ có tên bệnh.
- [ ] Chuyển migration tự viết sang Alembic; tách bước seed và nhập ICD khỏi lúc khởi động.
- [ ] Bổ sung ESLint và kiểm thử giao diện.
