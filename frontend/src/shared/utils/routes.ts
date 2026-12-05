import type { Page } from '../types/index';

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

const DISEASE_PARAM = 'bai';

export type Route = { page: Page; diseaseId: string | null };

export function parseLocation(location: Location = window.location): Route {
  const path = location.pathname.replace(/\/+$/, '') || '/';
  const page = (Object.keys(PAGE_PATHS) as Page[]).find((key) => PAGE_PATHS[key] === path);
  const diseaseId = new URLSearchParams(location.search).get(DISEASE_PARAM);
  return {
    page: page ?? 'home',
    diseaseId: diseaseId && /^[\w-]{1,80}$/.test(diseaseId) ? diseaseId : null,
  };
}

export function buildUrl({ page, diseaseId }: Route): string {
  const query = diseaseId ? `?${DISEASE_PARAM}=${encodeURIComponent(diseaseId)}` : '';
  return PAGE_PATHS[page] + query;
}
