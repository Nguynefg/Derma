# Bố cục và tiêu chí kiểm tra giao diện

## Bố cục chung

- **Thanh trên cùng** (máy tính, từ 900px): logo (về trang chủ) · Thư viện · Triệu chứng · Trợ lý AI · Kiểm tra ảnh. Bên phải là nút đổi giao diện sáng/tối và nút đăng nhập hoặc tài khoản.
- **Điện thoại** (dưới 900px): thanh điều hướng cố định ở đáy gồm Trang chủ · Thư viện · Trợ lý · Ảnh da · Thêm. Nút "Thêm" mở menu có Lịch sử, Nguồn tham khảo, Tài khoản, Quản trị.
- **Giao diện "Derma 2.0"**: màu tím mận (`--purple`) với một màu nhấn san hô (`--coral`) cho số liệu và cảnh báo. Toàn bộ biến màu, bo góc nằm ở đầu `frontend/src/shared/styles/derma2.css`.
- **Ảnh trên thẻ bài**: chỉ dùng tranh minh họa (`illustrations/`), không dùng ảnh lâm sàng (`diseases/`); bài chưa có tranh riêng dùng tranh của chuyên khoa.
- **Chân trang**: lưu ý "chỉ để tham khảo", liên kết Nguồn và Lịch sử.
- **Thông báo**: toast cho kết quả thao tác; modal cho đăng nhập và chi tiết bệnh.

## Các trang

| Trang | Thành phần chính |
|---|---|
| Tổng quan | Ô tìm kiếm nhanh, lối tắt tới các chức năng, nhóm chủ đề nổi bật |
| Thư viện bệnh lý | Ô tìm kiếm, bộ lọc chuyên khoa và nhóm, thẻ bệnh có ảnh bìa, phân trang, danh mục ICD-11 |
| Chi tiết bệnh | Tên tiếng Việt và tiếng Anh, tóm tắt, tổng quan, yếu tố liên quan, chăm sóc, tài liệu nguồn, nút lưu bài |
| Tra cứu triệu chứng | Danh sách dấu hiệu theo nhóm, trạng thái có / không / chưa rõ, kết quả xếp hạng |
| Trợ lý AI | Khung hội thoại, đính kèm ảnh, công tắc cho phép AI bên ngoài, nguồn thư viện và nguồn web tách riêng |
| Kiểm tra hình ảnh | Tải ảnh, chọn vùng, chọn loại ảnh (lâm sàng / soi da), kết quả chất lượng và nhóm ảnh, ảnh đã lưu |
| Lịch sử tra cứu | Danh sách lượt tra cứu đã lưu, xóa từng mục hoặc xóa tất cả |
| Tài khoản cá nhân | Hồ sơ, đổi mật khẩu, bài đã lưu |
| Quản trị nội dung | Bài viết, tài liệu và phiên bản, tài khoản, nhãn ảnh, thống kê, nhật ký |
| Nguồn tham khảo | Nguồn dữ liệu ICD-11 và ghi công ảnh |

## Tiêu chí kiểm tra

| Mã | Tiêu chí |
|---|---|
| UI-01 | Mọi nhãn, nút và thông báo lỗi hiển thị tiếng Việt có dấu đúng |
| UI-02 | Bố cục không vỡ ở các độ rộng 360 px, 768 px và 1280 px |
| UI-03 | Chế độ sáng và tối đều đọc được (tương phản đủ) |
| UI-04 | Điều khiển được toàn bộ bằng bàn phím; modal giữ focus và đóng bằng Esc |
| UI-05 | Trạng thái đang tải dùng skeleton; lỗi mạng có thông báo và nút thử lại |
| UI-06 | Khách dùng được tìm kiếm, triệu chứng, hỏi đáp và phân tích ảnh không lưu mà không bị yêu cầu đăng nhập |
| UI-07 | Thao tác cần tài khoản (lưu bài, lịch sử, lưu ảnh) mở hộp đăng nhập thay vì báo lỗi |
| UI-08 | Mục Quản trị chỉ hiện với tài khoản `admin` |
| UI-09 | Kết quả triệu chứng, hỏi đáp và ảnh luôn kèm lưu ý "không thay thế chẩn đoán" |
| UI-10 | Kết quả "Chưa xác định" được hiển thị rõ, không ép ảnh vào một bệnh |
