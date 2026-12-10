# Derma: giao diện

React 19 + TypeScript + Vite 7. Hiệu ứng dùng GSAP, biểu tượng dùng lucide-react.

## Lệnh

```powershell
npm install
npm run dev      # chạy thử ở http://localhost:5173 (API chuyển tiếp sang backend cổng 8000)
npm run build    # tạo frontend/dist, backend phục vụ thư mục này
npx tsc --noEmit # kiểm tra kiểu
npx prettier --check src
```

## Cấu trúc `src/`

```
app/            main.tsx, App.tsx, routes.ts, navigation.ts
  layout/       SiteHeader, SiteFooter, MobileTabBar
features/       home, library, symptoms, assistant, images,
                history, profile, admin, auth, sources
shared/         api, components, styles, types, utils, data
```

- Thêm trang mới: tạo `features/<tên>/<Tên>Page.tsx`, khai báo đường dẫn trong `app/routes.ts` và tên trong `app/navigation.ts`, rồi gắn vào `App.tsx` bằng `lazy()`.
- CSS toàn trang nạp qua `shared/styles/index.css` theo thứ tự đánh số; file số lớn ghi đè file số nhỏ. CSS riêng của một trang đặt cạnh trang đó.
- Ảnh minh họa nằm trong `public/assets/library/illustrations/`. Bản nhỏ 640px cho thẻ bài ở `w640/`, tạo bằng `scripts\make-thumbs.cmd`.
