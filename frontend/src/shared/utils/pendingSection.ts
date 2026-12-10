/**
 * Phần cần cuộn tới khi bài viết mở xong, ví dụ "Dễ nhầm với" khi đi từ kết quả Kiểm tra ảnh.
 * Chỉ dùng một lần và hết hạn sau vài giây, để bài không tải được không làm bài mở sau bị cuộn theo.
 */
const MAX_AGE_MS = 8000;
let pending = { id: '', at: 0 };

export const openAtSection = (id: string) => {
  pending = { id, at: Date.now() };
};

export const takePendingSection = () => {
  const { id, at } = pending;
  pending = { id: '', at: 0 };
  return Date.now() - at < MAX_AGE_MS ? id : '';
};
