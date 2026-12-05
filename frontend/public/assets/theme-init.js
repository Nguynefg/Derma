// Áp dụng giao diện sáng/tối đã lưu trước khi React chạy, tránh chớp màu khi tải trang.
// Để ở tệp riêng vì chính sách bảo mật (CSP) chặn script viết thẳng trong HTML.
try {
  document.documentElement.dataset.theme = localStorage.getItem('derma-theme') === 'dark' ? 'dark' : 'light';
} catch (e) {
  /* Không đọc được localStorage thì để mặc định sáng. */
}
