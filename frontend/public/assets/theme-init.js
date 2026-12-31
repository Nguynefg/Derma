// Áp dụng giao diện sáng/tối đã lưu trước khi React chạy, tránh chớp màu khi tải trang.
// Để ở tệp riêng vì chính sách bảo mật (CSP) chặn script viết thẳng trong HTML.
try {
  const dark = localStorage.getItem('derma-theme') === 'dark';
  document.documentElement.dataset.theme = dark ? 'dark' : 'light';
  // Màu thanh địa chỉ trên điện thoại; ThemeToggle (Visuals.tsx) đổi tiếp khi bấm nút.
  if (dark) document.querySelector('meta[name="theme-color"]').content = '#1b1e23';
} catch (e) {
  /* Không đọc được localStorage thì để mặc định sáng. */
}
