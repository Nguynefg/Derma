import { useEffect, useState } from 'react';
import { api } from '../../../shared/api/api';
import type { Disease, User } from '../../../shared/types/index';

/** Bài viết đã lưu của người dùng: tải khi đăng nhập, lưu / bỏ lưu từ trang bài và trang tài khoản. */
export function useBookmarks({
  user,
  toast,
  requireAuth,
}: {
  user: User | null;
  toast: (message: string) => void;
  requireAuth: () => void;
}) {
  const [saved, setSaved] = useState<Disease[]>([]);
  // Đã tải xong danh sách của tài khoản nào; so với user.id để biết ngay là đang chờ, không trễ một nhịp.
  const [loadedFor, setLoadedFor] = useState('');
  const [savedError, setSavedError] = useState('');
  const [reload, setReload] = useState(0);
  const [bookmarkBusy, setBookmarkBusy] = useState(false);
  useEffect(() => {
    setSaved([]);
    setSavedError('');
    setLoadedFor('');
    if (!user) return;
    const controller = new AbortController();
    api<Disease[]>('/bookmarks', { signal: controller.signal })
      .then((rows) => {
        if (!controller.signal.aborted) setSaved(rows);
      })
      .catch((e) => {
        if (!controller.signal.aborted) setSavedError((e as Error).message);
      })
      .finally(() => {
        if (!controller.signal.aborted) setLoadedFor(user.id);
      });
    return () => controller.abort();
  }, [user?.id, reload]);

  const unsave = async (id: string) => {
    await api('/bookmarks/' + id, { method: 'DELETE' });
    setSaved((rows) => rows.filter((d) => d.id !== id));
  };
  const toggleBookmark = async (d: Disease) => {
    if (!user) {
      requireAuth();
      return;
    }
    if (bookmarkBusy) return;
    setBookmarkBusy(true);
    try {
      if (saved.some((s) => s.id === d.id)) {
        await unsave(d.id);
        toast('Đã bỏ lưu bài viết.');
      } else {
        await api('/bookmarks/' + d.id, { method: 'PUT' });
        setSaved((rows) => [d, ...rows.filter((s) => s.id !== d.id)]);
        toast('Đã thêm vào bài viết đã lưu.');
      }
    } catch (e) {
      toast((e as Error).message);
    } finally {
      setBookmarkBusy(false);
    }
  };
  return {
    saved,
    savedLoading: Boolean(user) && loadedFor !== user?.id,
    savedError,
    retrySaved: () => setReload((n) => n + 1),
    isSaved: (id: string) => saved.some((d) => d.id === id),
    unsave,
    toggleBookmark,
    bookmarkBusy,
  };
}
