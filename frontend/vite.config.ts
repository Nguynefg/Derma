import { defineConfig } from 'vite';
import react from '@vitejs/plugin-react';

// Tháng/năm build, hiện ở chân trang ("Cập nhật 12/2026").
const now = new Date();
const BUILD_MONTH = `${now.getMonth() + 1}/${now.getFullYear()}`;

// Keep source paths as supplied; avoids native realpath failures on restricted Windows checkouts.
export default defineConfig({
  plugins: [react()],
  define: { __BUILD_MONTH__: JSON.stringify(BUILD_MONTH) },
  resolve: { preserveSymlinks: true },
  server: {
    proxy: { '/api': 'http://127.0.0.1:8000' },
  },
});
