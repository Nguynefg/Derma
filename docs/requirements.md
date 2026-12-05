# Yêu cầu và Use Case

## Tác nhân

| Tác nhân | Mô tả |
|---|---|
| Khách | Người truy cập chưa đăng nhập |
| Người dùng | Có tài khoản (mật khẩu hoặc Google) |
| Quản trị viên | Tài khoản có vai trò `admin`, tạo bằng `python -m app.admin` |

## Yêu cầu chức năng

| Mã | Yêu cầu | Tác nhân |
|---|---|---|
| FR-01 | Tìm bệnh theo tên tiếng Việt, tên tiếng Anh hoặc từ khóa; lọc theo chuyên khoa và nhóm; phân trang, sắp xếp | Khách |
| FR-02 | Xem chi tiết bài bệnh lý: tóm tắt, tổng quan, yếu tố liên quan, chăm sóc, tài liệu nguồn, liên kết ICD-11 | Khách |
| FR-03 | Chọn một hoặc nhiều dấu hiệu (có / không / chưa rõ) để tìm bài liên quan | Khách |
| FR-04 | Hỏi đáp dựa trên tài liệu thư viện, trả đoạn trích kèm nguồn | Khách |
| FR-05 | Dùng AI bên ngoài khi thư viện không có tài liệu, chỉ khi người dùng cho phép | Khách |
| FR-06 | Kiểm tra chất lượng ảnh, chọn vùng ảnh, phân loại nhóm ảnh bằng mô hình cục bộ; trả "Chưa xác định" khi chưa đủ cơ sở | Khách |
| FR-07 | Đăng ký, đăng nhập, đăng xuất; đăng nhập Google | Khách |
| FR-08 | Sửa hồ sơ, đổi mật khẩu | Người dùng |
| FR-09 | Lưu và bỏ lưu bài viết | Người dùng |
| FR-10 | Lưu lịch sử tra cứu (cần đồng ý), xem và xóa lịch sử | Người dùng |
| FR-11 | Lưu ảnh riêng (tối đa 50 ảnh), xem và xóa ảnh | Người dùng |
| FR-12 | Tạo, sửa, xuất bản bài bệnh lý | Quản trị viên |
| FR-13 | Quản lý tài liệu và các phiên bản tài liệu | Quản trị viên |
| FR-14 | Quản lý tài khoản và vai trò | Quản trị viên |
| FR-15 | Gắn nhãn ảnh tham chiếu | Quản trị viên |
| FR-16 | Xem thống kê và nhật ký thao tác quản trị | Quản trị viên |

## Yêu cầu phi chức năng

| Mã | Yêu cầu |
|---|---|
| NFR-01 | Giao diện và thông báo lỗi bằng tiếng Việt |
| NFR-02 | Mật khẩu băm bằng scrypt; mật khẩu mới có 6–128 ký tự, gồm chữ hoa, chữ thường, số và ký tự đặc biệt |
| NFR-03 | Phiên đăng nhập 12 giờ, cookie `HttpOnly`; mọi thao tác thay đổi dữ liệu cần `X-CSRF-Token` |
| NFR-04 | Chặn yêu cầu từ nguồn (Origin) không nằm trong `ALLOWED_ORIGINS` |
| NFR-05 | Giới hạn kích thước yêu cầu 6 MB; giới hạn tần suất đăng nhập, hỏi đáp và phân tích ảnh |
| NFR-06 | Ảnh được chuẩn hóa và xóa metadata trước khi lưu; tên tệp ảnh là UUID |
| NFR-07 | Kết quả chỉ để tham khảo, không thay thế chẩn đoán của bác sĩ |
| NFR-08 | Có kiểm thử tự động cho backend (`backend/tests`) và chạy trên GitHub Actions |

## Use Case chính

### UC-01 Tra cứu bệnh lý
Khách nhập từ khóa → hệ thống tìm theo tên và bí danh → hiển thị danh sách → khách mở một bài để xem chi tiết.
Ngoại lệ: không có kết quả → gợi ý đổi từ khóa hoặc dùng tra cứu triệu chứng.

### UC-02 Tra cứu theo triệu chứng
Khách chọn dấu hiệu → hệ thống xếp hạng bài theo mức trùng khớp → hiển thị kết quả kèm lưu ý tham khảo.

### UC-03 Hỏi đáp tài liệu
Khách đặt câu hỏi → hệ thống truy xuất BM25 → trả đoạn trích kèm nguồn.
Ngoại lệ: không có tài liệu → báo chưa tìm thấy; nếu khách cho phép thì gọi AI bên ngoài (xem [hybrid-ai.md](hybrid-ai.md)).

### UC-04 Phân tích ảnh
Khách tải ảnh và chọn vùng → kiểm tra định dạng, kích thước (mỗi chiều tối thiểu 224 px) và chất lượng → mô hình phân loại nhóm → đối chiếu bài viết.
Ngoại lệ: chưa cài mô hình, ảnh ngoài phạm vi hoặc điểm thấp → "Chưa xác định".

### UC-05 Quản lý tài khoản cá nhân
Người dùng đăng nhập → lưu bài, xem lịch sử, quản lý ảnh, sửa hồ sơ.

### UC-06 Biên tập nội dung
Quản trị viên tạo hoặc sửa bài → lưu phiên bản → xuất bản. Mỗi thao tác được ghi nhật ký.
