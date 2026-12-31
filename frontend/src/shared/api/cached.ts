import { api } from './api';

/**
 * Dữ liệu công khai đã tải trong phiên: mở lại trang vừa xem (hoặc trang đã tải trước) thì hiện ngay.
 * Chỉ giữ trong bộ nhớ của tab, vài phút; clearCached() xóa hết sau khi quản trị viên sửa nội dung.
 */
const FRESH_MS = 5 * 60_000;
const LIMIT = 80;
type Entry = { at: number; request: Promise<unknown>; value?: unknown };
const entries = new Map<string, Entry>();

const fresh = (path: string) => {
  const entry = entries.get(path);
  return entry && Date.now() - entry.at < FRESH_MS ? entry : undefined;
};

export function cachedGet<T>(path: string): Promise<T> {
  const hit = fresh(path);
  if (hit) return hit.request as Promise<T>;
  const entry: Entry = { at: Date.now(), request: api<T>(path) };
  entries.delete(path);
  entries.set(path, entry);
  entry.request.then(
    (value) => (entry.value = value),
    () => entries.get(path) === entry && entries.delete(path), // lỗi thì lần sau tải lại
  );
  if (entries.size > LIMIT) entries.delete(entries.keys().next().value!);
  return entry.request as Promise<T>;
}

/** Bản đã tải xong, hoặc undefined nếu phải chờ. */
export const cachedValue = <T>(path: string) => fresh(path)?.value as T | undefined;

/** Tải trước, không quan tâm kết quả. */
export const prefetch = (path: string) => void cachedGet(path).catch(() => {});

export const clearCached = () => entries.clear();
