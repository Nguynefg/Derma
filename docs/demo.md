# Kịch bản demo Derma

Thời lượng khoảng 12 phút. Chạy trên máy đã cài theo `README.md`, có tài khoản admin và (nếu demo nhận diện bằng AI) khóa Gemini trong `.env`.

## Chuẩn bị (trước buổi demo)

1. Chạy `.\start.cmd`, đợi dòng `Derma: http://127.0.0.1:8000`, mở trang trong trình duyệt.
2. Đăng xuất (bắt đầu với vai trò khách).
3. Chuẩn bị một ảnh da để thử, ví dụ tải về ảnh bạch biến có trong thư viện:
   `frontend/public/assets/library/diseases/vitiligo.webp`.
4. Kiểm tra nhanh: `.\.venv\Scripts\python.exe -m pytest backend\tests -q` phải qua hết.
5. Máy demo phải có mô hình ảnh trong `backend/models/active/` (`best.pt`, `model-card.json`, `evaluation.json`). Thư mục này **không có trong git**: bản clone mới sẽ báo "mô hình AI chưa sẵn sàng" cho tới khi chép vào.
6. Gemini có lúc quá tải (503) hoặc giới hạn lượt (429). Ảnh chỉ gửi tới Gemini khi bấm nút "Hỏi thêm Gemini" ở phần kết quả, nên phần demo chính dùng mô hình cục bộ; chỉ bấm nút này khi đã thử được ngay trước buổi demo.

## 1. Trang chủ và Thư viện (2 phút)

| Bước | Thao tác | Điều cần chỉ ra |
|---|---|---|
| 1.1 | Mở Trang chủ | Ô tìm tên bệnh, bài nổi bật kèm các bệnh dễ nhầm (có lây / không lây), lối vào tra dấu hiệu và kiểm tra ảnh, danh sách chuyên khoa |
| 1.2 | Gõ `vay nen` (không dấu) rồi Tìm | Tìm không cần dấu, ra bài "Vảy nến" |
| 1.3 | Mở bài Vảy nến | Ảnh lâm sàng che mờ, bấm mới xem, có ghi công Wikimedia; các mục Dấu hiệu, Khi nào cần đi khám, Có lây không, **Dễ nhầm với**, Nguồn tham khảo |
| 1.4 | Bấm một bệnh trong "Dễ nhầm với" | Liên kết sang bài liên quan |
| 1.5 | Vào Thư viện, lọc theo chuyên khoa Da liễu, sang trang 2 | Lọc và phân trang |
| 1.6 | Mở một mục ICD-11 (ví dụ `/thu-vien/muc/3910`) | Danh mục WHO đã dịch tiếng Việt |

## 2. Tra theo triệu chứng (1 phút)

| Bước | Thao tác | Điều cần chỉ ra |
|---|---|---|
| 2.1 | Vào Triệu chứng, chọn "Ngứa", "Đỏ da" và "Bong vảy" | Danh sách bài xếp theo số dấu hiệu trùng |
| 2.2 | Chỉ ra dòng nhắc "chỉ để tham khảo" | Hệ thống không chẩn đoán |

## 3. Kiểm tra ảnh (3 phút)

| Bước | Thao tác | Điều cần chỉ ra |
|---|---|---|
| 3.1 | Vào Kiểm tra ảnh, kéo thả ảnh đã chuẩn bị, khoanh vùng da | Xem trước và cắt vùng |
| 3.2 | Bấm "Kiểm tra ảnh này" | Mô hình cục bộ v6+v7 (khoảng 1,5 giây) trả 3 nhóm có thể phù hợp kèm bài đọc; điểm quá thấp thì không nêu tên nhóm; ảnh giống tổn thương tiền ung thư hoặc ung thư da thì có khung "Nên đi khám da liễu sớm" |
| 3.3 | Mở mục "Giới hạn của mô hình" | 24 nhóm, nhóm đúng đứng đầu 57,7%, nằm trong 3 gợi ý 80,4% (ảnh tự chụp: 38,7% và 71,6%); chưa thẩm định lâm sàng |
| 3.4 | Thử một ảnh không phải da (ảnh chụp màn hình), rồi bấm "Hỏi thêm Gemini" ở phần kết quả | Hệ thống từ chối: ảnh không phù hợp |
| 3.5 | Bấm "Hỏi trợ lý về kết quả này" | Chuyển sang Trợ lý kèm ngữ cảnh ảnh |

## 4. Trợ lý hỏi đáp (2 phút)

| Bước | Câu hỏi | Điều cần chỉ ra |
|---|---|---|
| 4.1 | `Vảy nến có lây không?` | Trả đúng mục "Có lây không" của bài, kèm nguồn bấm mở được |
| 4.2 | `Còn cách chăm sóc thì sao?` | Hiểu câu hỏi nối tiếp, vẫn trả lời về Vảy nến |
| 4.3 | `Nổi mề đay rồi khó thở` | Khung đỏ **Cần đi khám ngay**, nhắc gọi 115 |
| 4.4 | `cách nấu phở bò` | Không có trong thư viện: báo chưa đủ thông tin, không bịa |

## 5. Tài khoản và Quản trị (4 phút)

| Bước | Thao tác | Điều cần chỉ ra |
|---|---|---|
| 5.1 | Đăng nhập tài khoản thường, lưu bài Vảy nến, xem Lịch sử | Cá nhân hóa; tự xóa được lịch sử |
| 5.2 | Thử mở `/quan-tri` | Người dùng thường bị chặn |
| 5.3 | Đăng xuất, đăng nhập admin, mở Quản trị → Tổng quan | Số liệu, trạng thái mô hình, nhật ký quản trị |
| 5.4 | Tab Ảnh chờ duyệt | Ảnh người dùng gửi kèm nhãn AI gợi ý; bấm **Duyệt** để thành ảnh mẫu; icon thùng rác để xóa; "Xóa tất cả" chỉ xóa ảnh đang hiện |
| 5.5 | Ảnh có nhãn bệnh chưa có trong thư viện → "Mở bài nháp" | Bài nháp AI viết sẵn, có nguồn, chưa xuất bản, chờ admin biên tập |
| 5.6 | Tab Nội dung thư viện: sửa một câu trong phần "Khi nào cần đi khám", lưu | Mở lại bài ở trang công khai thấy nội dung mới; nhật ký ghi thao tác |
| 5.7 | Tab Tài liệu: sửa tài liệu | Tạo phiên bản mới có checksum SHA-256 |

## Kết thúc

Nhắc lại phạm vi: Derma là thư viện tham khảo có dẫn nguồn, không thay thế khám và chẩn đoán của bác sĩ.

## Nếu có sự cố

| Sự cố | Cách xử lý |
|---|---|
| Phân tích ảnh báo "Tạm thời chưa xác minh được ảnh" | Gemini đang quá tải hoặc chưa có khóa: bấm "Kiểm tra ảnh này" lại để dùng mô hình cục bộ |
| Trang báo "Frontend chưa build" | Chạy `npm run build` trong `frontend` |
| Cổng 8000 đang bận | `set DERMA_PORT=8001` rồi chạy lại `start.cmd` |
