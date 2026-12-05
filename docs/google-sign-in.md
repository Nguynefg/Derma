# Đăng nhập bằng Google

Website dùng Google Identity Services. Backend chỉ tin mã `id_token` đã được Google ký; sau khi xác minh, hệ thống tạo phiên đăng nhập riêng của Derma (cookie `derma_session`).

## Cấu hình

1. Vào Google Cloud Console → **APIs & Services → Credentials** → **Create credentials → OAuth client ID**, chọn loại **Web application**.
2. Tại **Authorized JavaScript origins**, thêm địa chỉ website, ví dụ:
   - `http://localhost` và `http://localhost:8000`
   - `http://127.0.0.1:8000` (nếu truy cập bằng địa chỉ này)
3. Sao chép Client ID (dạng `...apps.googleusercontent.com`) vào tệp `.env` ở thư mục gốc dự án:

   ```env
   GOOGLE_CLIENT_ID=1234567890-abc.apps.googleusercontent.com
   ```

4. Khởi động lại máy chủ. Nút đăng nhập Google chỉ hiện khi `GET /api/v1/auth/providers` trả về `client_id`.

Client ID sai định dạng được coi như chưa cấu hình. Không cần Client Secret vì backend chỉ xác minh `id_token`.

## Luồng xử lý

1. Giao diện gọi `GET /api/v1/auth/providers`. Backend trả `client_id` và một `nonce`, đồng thời lưu nonce trong cookie `derma_google_nonce` (10 phút, `SameSite=Strict`).
2. Google trả `credential` cho giao diện; giao diện gửi `POST /api/v1/auth/google`.
3. Backend xác minh chữ ký, `audience`, `nonce` và yêu cầu `email_verified = true`.
4. Nếu tài khoản Google (`sub`) đã liên kết: đăng nhập vào tài khoản đó.
   Nếu chưa: tạo tài khoản mới với vai trò `user` và liên kết `sub` trong bảng `GoogleIdentity`.

## Giới hạn hiện tại

- Nếu email Google đã tồn tại dưới dạng tài khoản mật khẩu, hệ thống trả lỗi 409 và **không tự gộp tài khoản**. Đây là chủ ý để tránh chiếm quyền qua email trùng. Người dùng cần đăng nhập bằng mật khẩu.
- Tài khoản tạo qua Google có mật khẩu ngẫu nhiên, không dùng được để đăng nhập bằng mật khẩu.
- Khi chạy qua HTTPS, đặt `COOKIE_SECURE=true` và thêm tên miền vào `ALLOWED_ORIGINS`.
