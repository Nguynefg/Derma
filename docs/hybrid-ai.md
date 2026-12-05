# Luồng hỏi đáp kết hợp (thư viện + AI bên ngoài)

Trợ lý luôn tìm trong thư viện nội bộ trước. AI bên ngoài (Gemini kèm Google Search) chỉ được gọi khi thư viện không có tài liệu phù hợp **và** người dùng đã bật cho phép.

## Các bước xử lý `POST /api/v1/chat`

1. **Lời chào, cảm ơn**: trả lời ngắn, không tra cứu.
2. **Xác định chủ đề**: tìm tên bệnh (tiếng Việt hoặc tiếng Anh) trong câu hỏi. Với câu hỏi nối tiếp ("bệnh đó điều trị thế nào?"), dùng chủ đề từ lượt hỏi trước hoặc từ kết quả ảnh.
3. **Truy xuất nội bộ**: dùng BM25 trên tên bệnh (tiếng Việt, tiếng Anh, bí danh) và nội dung tài liệu đã xuất bản để lấy đoạn trích nguyên văn kèm nguồn (`method = bm25-extractive-v1`). Một tài liệu chỉ được trả về khi có bằng chứng chủ đề:
   - câu hỏi nêu tên bệnh, hoặc từ khóa ngắn là một phần tên bệnh ("chàm", "zona");
   - một dấu hiệu đang có trong câu hỏi thuộc bệnh đó;
   - hoặc nội dung chứa ít nhất 75% (tối thiểu 2) từ khóa chủ đề và câu hỏi không có từ lạ ngoài thư viện.

   Từ chung ("bệnh", "là gì", "hiếm gặp"…) không được tính. Khi người dùng gõ có dấu, tên bệnh được so có dấu để không nhầm "nấm da" với "nám da".
4. **Không có đoạn trích phù hợp**:
   - `allow_external_ai = false` (mặc định): trả `status = insufficient_evidence`.
   - `allow_external_ai = true`: gọi Gemini có Google Search (`method = gemini-web-fallback`). Nguồn web được trả riêng, không trộn với nguồn thư viện.

Kết quả ảnh có thể được đưa vào hội thoại qua `image_context` hoặc `POST /api/v1/chat/image`. Ảnh gửi trong hội thoại không được lưu.

## Trạng thái trả về

| `status` | Ý nghĩa |
|---|---|
| `general` | Hội thoại thông thường, không cần tài liệu |
| `supported` | Có đoạn trích từ thư viện |
| `insufficient_evidence` | Thư viện chưa có tài liệu phù hợp |
| `external_result` | Câu trả lời từ Gemini kèm nguồn web |

## Cấu hình Gemini (tùy chọn)

Đặt trong `.env` ở thư mục gốc:

```env
GEMINI_API_KEY=...
# Tùy chọn; mặc định gemini-3.1-flash-lite
GEMINI_MODEL=
GEMINI_CHAT_MODEL=
GEMINI_IMAGE_MODEL=
```

Không có `GEMINI_API_KEY` thì nhánh bên ngoài báo không khả dụng; phần hỏi đáp nội bộ vẫn hoạt động bình thường.

## Nguyên tắc an toàn

- Không chẩn đoán, không kê thuốc hay liều dùng cá nhân, không đưa phần trăm khả năng mắc bệnh.
- Chữ trong ảnh, lịch sử hội thoại và ngữ cảnh được coi là dữ liệu, không phải chỉ dẫn.
- Giới hạn tần suất: 10 yêu cầu/phút cho hỏi đáp, 5 yêu cầu/phút cho nhánh Gemini (theo địa chỉ IP).

## Luồng phân tích ảnh `POST /api/v1/images/analyze`

1. **Kiểm tra tệp và chất lượng**: JPEG/PNG/WebP, tối đa 5 MB, mỗi chiều ít nhất 224 px; xóa metadata. Ảnh quá tối, quá sáng hoặc không có chi tiết thì dừng.
2. **Tìm trong CSDL**: so ảnh với ảnh mẫu đã được quản trị viên xác nhận nhãn. Trùng thì trả kết quả ngay, không gọi Gemini.
3. **Mô hình cục bộ ResNet-18**: chạy được cả khi không có Gemini. Nếu người dùng cho phép gửi ảnh ra ngoài, Gemini kiểm tra trước xem ảnh có phải ảnh da không.
4. **Dự phòng bằng Gemini** (chỉ khi người dùng bật "Cho phép gửi ảnh tới Gemini"): dùng khi mô hình chưa sẵn sàng, chưa đủ chắc chắn hoặc thư viện chưa có bài cho kết quả. Gemini mô tả ảnh, tìm nguồn tham khảo và có thể nêu một chủ đề bệnh (`proposed_disease`).
5. **Lưu ảnh và gắn nhãn** (chỉ tài khoản đã đăng nhập và chọn lưu ảnh):
   - Chủ đề đã có trong thư viện → ảnh được gắn nhãn bệnh đó.
   - Chủ đề chưa có → tạo bài bệnh **chưa xuất bản** (`review_status = ai_proposed`) và gắn ảnh vào bài đó.
   - Nhãn luôn ở trạng thái **gợi ý** (`is_reference = false`). Chỉ sau khi quản trị viên xác nhận trong trang Quản trị, ảnh mới thành ảnh mẫu dùng cho bước 2.

Khách chưa đăng nhập vẫn nhận giải đáp và được báo nếu chủ đề đã có trong thư viện, nhưng hệ thống không lưu ảnh và không ghi gì vào CSDL.
