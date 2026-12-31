import type { Disease } from '../../shared/types/index';

export const PAGE_SIZE = 12;

export type LibraryEntry = {
  id: string;
  type: 'article' | 'icd';
  title: string;
  code: string | null;
  category: string;
  summary: string;
  article?: Disease;
  icd?: { chapter?: string; chapter_title?: string; group_name?: string; original_title?: string };
};
export type LibraryResults = {
  items: LibraryEntry[];
  total: number;
  article_count: number;
  icd_count: number;
  /** Chỉ có khi danh sách mặc định gồm bài viết: số mục tra cứu tìm/lọc được thêm. */
  searchable_icd?: number | null;
};
export type LibraryQuery = {
  q?: string;
  specialty?: string;
  site?: string;
  letter?: string;
  sort?: string;
  page?: number;
};

/** Địa chỉ API của một trang kết quả; mặc định là trang đầu của thư viện. */
export const libraryPath = ({
  q = '',
  specialty = '',
  site = '',
  letter = '',
  sort = 'name',
  page = 1,
}: LibraryQuery = {}) =>
  '/library/search?' +
  new URLSearchParams({
    q,
    content_type: 'all',
    specialty,
    site,
    letter,
    sort,
    page: String(page),
    page_size: String(PAGE_SIZE),
  });
