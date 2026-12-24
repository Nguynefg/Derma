import type { Page } from '../shared/types/index';

// Đường dẫn của từng trang; backend (app/main.py) cũng phải biết danh sách này để trả index.html khi F5.
export const PAGE_PATHS: Record<Page, string> = {
  home: '/',
  library: '/thu-vien',
  questions: '/tro-ly',
  symptoms: '/trieu-chung',
  images: '/hinh-anh',
  history: '/lich-su',
  sources: '/nguon',
  profile: '/tai-khoan',
  admin: '/quan-tri',
};

/**
 * Bài viết là trang con của Thư viện:
 * - /thu-vien/<tên-bài>   bài biên soạn (tên-bài là slug; mã số cũng được nhận rồi đổi sang slug)
 * - /thu-vien/muc/<mã>    mục tra cứu trong danh mục phân loại
 */
export type Article = { kind: 'article' | 'entry'; key: string };
export type Route = { page: Page; article: Article | null };

const ENTRY_SEGMENT = 'muc';
const KEY = /^[\w-]{1,80}$/;
// Liên kết cũ dạng /thu-vien?bai=<id> vẫn mở được, rồi được đổi sang đường dẫn mới.
const LEGACY_PARAM = 'bai';

export function parseLocation(location: Location = window.location): Route {
  const path = location.pathname.replace(/\/+$/, '') || '/';
  let parts: string[];
  try {
    parts = path.split('/').filter(Boolean).map(decodeURIComponent);
  } catch {
    parts = []; // Mã % sai trong địa chỉ: coi như đường dẫn không tồn tại.
  }
  if (parts[0] === PAGE_PATHS.library.slice(1) && parts.length > 1) {
    const entry = parts[1] === ENTRY_SEGMENT && parts.length === 3;
    const key = entry ? parts[2] : parts.length === 2 ? parts[1] : '';
    if (KEY.test(key))
      return { page: 'library', article: { kind: entry ? 'entry' : 'article', key } };
  }
  const page = (Object.keys(PAGE_PATHS) as Page[]).find((name) => PAGE_PATHS[name] === path);
  const legacy = new URLSearchParams(location.search).get(LEGACY_PARAM);
  if (legacy && KEY.test(legacy))
    return { page: 'library', article: { kind: 'article', key: legacy } };
  return { page: page ?? 'home', article: null };
}

/** Đường dẫn có thuộc trang web không (để báo "không tìm thấy trang"). */
export function isKnownPath(location: Location = window.location): boolean {
  const path = location.pathname.replace(/\/+$/, '') || '/';
  return Object.values(PAGE_PATHS).includes(path) || parseLocation(location).article !== null;
}

export function buildUrl({ page, article }: Route): string {
  if (article) {
    const key = encodeURIComponent(article.key);
    return `${PAGE_PATHS.library}/${article.kind === 'entry' ? ENTRY_SEGMENT + '/' : ''}${key}`;
  }
  return PAGE_PATHS[page];
}
