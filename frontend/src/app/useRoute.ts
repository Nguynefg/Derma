import { useEffect, useLayoutEffect, useRef, useState } from 'react';
import type { Disease, Page } from '../shared/types/index';
import { buildUrl, parseLocation, type Article } from './routes';
import { pageNames } from './navigation';

const smoothScroll = (): ScrollBehavior =>
  window.matchMedia('(prefers-reduced-motion: reduce)').matches ? 'instant' : 'smooth';

/**
 * Trang đang xem, bài đang đọc (trang con /thu-vien/<tên-bài>) và đồng bộ với URL:
 * F5 giữ nguyên chỗ đang xem, nút Back/Forward hoạt động, có thể chia sẻ liên kết tới một bài.
 */
export function useRoute({ canOpen }: { canOpen: (page: Page) => boolean }) {
  const [page, setPage] = useState<Page>(() => parseLocation().page);
  const [article, setArticle] = useState<Article | null>(() => parseLocation().article);
  // Tên bài: tiêu đề tab và dòng "Trang chủ > Thư viện > …".
  const [articleTitle, setArticleTitle] = useState('');
  // Menu trên điện thoại: đóng khi chuyển trang.
  const [mobile, setMobile] = useState(false);

  const go = (p: Page) => {
    if (!canOpen(p)) return;
    setPage(p);
    setArticle(null);
    setMobile(false);
    // Trang mới hiện ngay từ đầu; chỉ cuộn mượt khi bấm lại chính trang đang xem.
    window.scrollTo({ top: 0, behavior: p === page && !article ? smoothScroll() : 'instant' });
  };

  // Mở bài từ danh sách thư viện: nhớ vị trí cuộn để "Quay lại thư viện" trở về đúng chỗ, giữ nguyên
  // từ khóa, bộ lọc và số trang; quay lại chỉ cần lùi một bước lịch sử.
  const libraryScroll = useRef<number | null>(null);
  const fromLibrary = useRef(false);
  const showArticle = (next: Article) => {
    fromLibrary.current = page === 'library' && !article;
    if (fromLibrary.current) libraryScroll.current = window.scrollY;
    setArticleTitle('');
    setArticle(next);
    setPage('library');
    setMobile(false);
  };
  const openArticle = (d: Disease | string) =>
    showArticle({ kind: 'article', key: typeof d === 'string' ? d : d.slug || d.id });
  const openEntry = (id: string) => showArticle({ kind: 'entry', key: id });
  const closeArticle = () => {
    if ((window.history.state as { fromLibrary?: boolean } | null)?.fromLibrary)
      window.history.back();
    else setArticle(null);
  };

  // Địa chỉ dùng mã số hoặc tên cũ: thay bằng tên bài chuẩn mà không thêm mục lịch sử.
  const replaceUrl = useRef(false);
  const articleLoaded = (title: string, canonicalKey?: string) => {
    setArticleTitle(title);
    if (canonicalKey) {
      replaceUrl.current = true;
      setArticle((a) => (a ? { ...a, key: canonicalKey } : a));
    }
  };

  // Giữ danh sách thư viện (ẩn đi) khi đọc bài mở từ thư viện, để quay lại không phải tải lại.
  const [keepLibrary, setKeepLibrary] = useState(false);
  useEffect(() => {
    if (page !== 'library') {
      setKeepLibrary(false);
      libraryScroll.current = null;
    } else if (!article) setKeepLibrary(true);
  }, [page, article]);
  useLayoutEffect(() => {
    if (article) window.scrollTo({ top: 0, behavior: 'instant' });
    else if (libraryScroll.current !== null) {
      window.scrollTo({ top: libraryScroll.current, behavior: 'instant' });
      libraryScroll.current = null;
    }
  }, [article?.kind, article?.key]);

  useEffect(() => {
    document.title = (article ? articleTitle || 'Thư viện' : pageNames[page]) + ' · Derma';
  }, [page, article, articleTitle]);

  const firstSync = useRef(true);
  useEffect(() => {
    const url = buildUrl({ page, article });
    const current = window.location.pathname + window.location.search;
    if (url !== current) {
      // Lần đầu chỉ chuẩn hóa địa chỉ (vd. đường dẫn lạ, liên kết ?bai= cũ), không thêm mục lịch sử.
      const replace = firstSync.current || replaceUrl.current;
      window.history[replace ? 'replaceState' : 'pushState'](
        {
          fromLibrary:
            Boolean(article) && (replace ? window.history.state?.fromLibrary : fromLibrary.current),
        },
        '',
        url,
      );
    }
    fromLibrary.current = false;
    firstSync.current = false;
    replaceUrl.current = false;
  }, [page, article?.kind, article?.key]);

  useEffect(() => {
    window.history.scrollRestoration = 'manual';
    const restore = () => {
      const route = parseLocation();
      if (route.article?.key !== article?.key) setArticleTitle('');
      setPage(route.page);
      setArticle(route.article);
      setMobile(false);
    };
    window.addEventListener('popstate', restore);
    return () => window.removeEventListener('popstate', restore);
  }, [article]);

  return {
    page,
    setPage,
    article,
    keepLibrary,
    mobile,
    setMobile,
    go,
    openArticle,
    openEntry,
    closeArticle,
    articleLoaded,
  };
}
